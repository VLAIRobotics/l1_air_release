// All SDK entrypoints are test stubs: no CAN socket or motor can be accessed.
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <limits>
#include <fstream>
#include <hardware_interface/component_parser.hpp>
#include <sstream>
#include <stdexcept>
#include "xarm_hardware/v10_simple_hardware.hpp"
namespace {
using HW = xarm_hardware::XArm_v10HW;
using Ret = hardware_interface::return_type;
using Callback = hardware_interface::CallbackReturn;
std::array<xarm_sdk_mit_param_t,7> sent{};
double measured=0.3;
double joint1_override=std::numeric_limits<double>::quiet_NaN();
int transmissions=0,enables=0,disables=0,creates=0;
std::string requested_can;
bool fail_read=false;
void require(bool ok,const char* why) {if(!ok) throw std::runtime_error(why);}

}
extern "C" {
int xarm_sdk_create(const char* name,int,xarm_sdk_handle_t* h){++creates;requested_can=name;*h=&transmissions;return 0;}
int xarm_sdk_destroy(xarm_sdk_handle_t){return 0;}
int xarm_sdk_init_arm_motors(xarm_sdk_handle_t,const int*,const uint32_t*,const uint32_t*,int){return 0;}
int xarm_sdk_init_gripper_motor(xarm_sdk_handle_t,int,uint32_t,uint32_t){return 0;}
int xarm_sdk_enable_all(xarm_sdk_handle_t){++enables;return 0;}
int xarm_sdk_disable_all(xarm_sdk_handle_t){++disables;return 0;}
int xarm_sdk_set_callback_mode_state_all(xarm_sdk_handle_t){return 0;}
int xarm_sdk_refresh_all(xarm_sdk_handle_t){return fail_read?-4:0;}
int xarm_sdk_recv_all(xarm_sdk_handle_t,int){return 0;}
int xarm_sdk_get_arm_joint_states(xarm_sdk_handle_t,xarm_sdk_joint_state_t* s,int n){for(int j=0;j<n;++j)s[j]={static_cast<float>(j==0 && std::isfinite(joint1_override)?joint1_override:measured),0,0};return 0;}
int xarm_sdk_get_gripper_state(xarm_sdk_handle_t,xarm_sdk_joint_state_t* s){*s={0,0,0};return 0;}
int xarm_sdk_arm_mit_control(xarm_sdk_handle_t,const xarm_sdk_mit_param_t* p,int n){require(n==7,"DOF");std::copy_n(p,n,sent.begin());++transmissions;return 0;}
int xarm_sdk_gripper_mit_control(xarm_sdk_handle_t,const xarm_sdk_mit_param_t*){return 0;}
int xarm_sdk_get_last_error(char* b,int n){if(n)*b=0;return 0;}
}
int main(int argc,char** argv){try{
 require(argc==2,"URDF path required");std::ifstream f(argv[1]);std::string xml((std::istreambuf_iterator<char>(f)),{});
 auto components=hardware_interface::parse_control_resources_from_urdf(xml);
 require(components.size()==2,"expected two arms");
 for(auto i:components){
  const auto side=i.hardware_parameters.at("arm_prefix");
  require(i.hardware_class_type=="xarm_hardware/XArm_v10HW","real plugin");
  require(i.joints.size()==8,"arm channel count");
  HW h;require(h.on_init(i)==Callback::SUCCESS,"L1 init");
  require(requested_can==i.hardware_parameters.at("can_interface"),"CAN routing");
  require(h.export_state_interfaces().size()==24 && h.export_command_interfaces().size()==24,"interface count");
  auto rejected=[&](hardware_interface::HardwareInfo bad){int before=creates;HW invalid;require(invalid.on_init(bad)==Callback::ERROR && creates==before,"invalid mapping opened SDK");};
  auto bad=i;std::swap(bad.joints[0],bad.joints[1]);rejected(bad);
  bad=i;bad.hardware_parameters["robot_prefix"]="wrong_";rejected(bad);
  bad=i;auto name="l1_"+side+"joint2";auto pos=bad.original_xml.find("name=\""+name+"\"");require(pos!=std::string::npos,"joint XML");bad.original_xml.replace(pos+6,name.size(),"wrong_joint");rejected(bad);
  bad=i;auto lift=bad.original_xml.find("name=\"l1_lift_joint\"");auto fixed=bad.original_xml.find("type=\"fixed\"",lift);require(fixed!=std::string::npos,"fixed lift XML");bad.original_xml.replace(fixed,12,"type=\"prismatic\"");rejected(bad);
 }
 require(enables==0 && transmissions==0,"unexpected activation or motion");
 std::cout<<"L1 real routing, channels, root chain, invalid mapping guards: PASS; SDK calls stubbed; no activation\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
