cmake_minimum_required(VERSION 3.8)
project(l1_description)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY archive config launch meshes rviz urdf
  DESTINATION share/${PROJECT_NAME}
)

install(FILES l1.urdf
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
