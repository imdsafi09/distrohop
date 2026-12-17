cmake_minimum_required(VERSION 3.8)
project(hop_cpp)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra)
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME} "msg/Hop.msg" DEPENDENCIES geometry_msgs)

set(dependencies
  rclcpp
  std_msgs
  geometry_msgs
  tf2
  tf2_ros
  tf2_geometry_msgs
)

add_executable(hop_node src/hop_node.cpp)
ament_target_dependencies(hop_node ${dependencies})
rosidl_target_interfaces(hop_node ${PROJECT_NAME} "rosidl_typesupport_cpp")

install(TARGETS hop_node DESTINATION lib/${PROJECT_NAME})
ament_package()
