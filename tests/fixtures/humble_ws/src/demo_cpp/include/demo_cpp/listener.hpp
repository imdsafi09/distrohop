#pragma once
#include <rclcpp/rclcpp.hpp>
#include <std_msgs/msg/string.hpp>
#include <tf2_ros/buffer.h>
#include <tf2_ros/transform_listener.h>

class Listener : public rclcpp::Node
{
public:
  Listener();
private:
  void on_msg(const std_msgs::msg::String::SharedPtr msg);
  void on_count(std_msgs::msg::String::SharedPtr msg);
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr sub_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr sub2_;
  std::shared_ptr<tf2_ros::Buffer> buffer_;
};
