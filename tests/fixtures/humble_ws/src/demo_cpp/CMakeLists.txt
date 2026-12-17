cmake_minimum_required(VERSION 3.8)
project(demo_cpp)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)
find_package(message_filters REQUIRED)
find_package(cv_bridge REQUIRED)
find_package(Eigen3 REQUIRED)
find_package(PCL REQUIRED)
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME} "msg/Status.msg" DEPENDENCIES std_msgs)

set(dependencies
  rclcpp
  std_msgs
  sensor_msgs
  tf2_ros
  tf2_geometry_msgs
  message_filters
  cv_bridge
)

add_executable(listener src/listener.cpp)
target_include_directories(listener PUBLIC include)
ament_target_dependencies(listener ${dependencies} Eigen3 PCL)
rosidl_target_interfaces(listener ${PROJECT_NAME} "rosidl_typesupport_cpp")

add_executable(sync_node src/sync_node.cpp)
ament_target_dependencies(sync_node rclcpp sensor_msgs message_filters)
target_link_libraries(sync_node PRIVATE ${CMAKE_DL_LIBS})

# ament_target_dependencies(old_commented_out rclcpp)

install(TARGETS listener sync_node DESTINATION lib/${PROJECT_NAME})
ament_package()
