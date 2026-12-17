#include "demo_cpp/listener.hpp"
#include "tf2_geometry_msgs/tf2_geometry_msgs.h"
#include <cv_bridge/cv_bridge.h>
#include <rclcpp/qos_event.hpp>
#include <ament_index_cpp/get_package_share_directory.hpp>
#include <functional>

using std::placeholders::_1;

Listener::Listener() : Node("listener")
{
  // rclcpp::spin_some(this) in a comment must not be reported
  sub_ = create_subscription<std_msgs::msg::String>(
    "chatter", 10, std::bind(&Listener::on_msg, this, _1));
  sub2_ = create_subscription<std_msgs::msg::String>(
    "count", 10, std::bind(&Listener::on_count, this, _1));
  auto share = ament_index_cpp::get_package_share_directory("demo_cpp");
  (void)share;
  const char * s = "rclcpp::spin_some inside a string";
  (void)s;
}

void Listener::on_msg(const std_msgs::msg::String::SharedPtr msg)
{
  RCLCPP_INFO(get_logger(), "got %s", msg->data.c_str());
}

void Listener::on_count(std_msgs::msg::String::SharedPtr msg)
{
  msg->data += "!";  // changes the message: must not be auto-fixed
  RCLCPP_INFO(get_logger(), "%s", msg->data.c_str());
}

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<Listener>();
  rclcpp::executors::StaticSingleThreadedExecutor exec;
  exec.add_node(node);
  while (rclcpp::ok()) {
    rclcpp::spin_some(node);
  }
  rclcpp::shutdown();
  return 0;
}
