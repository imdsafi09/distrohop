// Written the Humble way on purpose. See tests/ros/old_ws/README.md.
#include <memory>

#include <rclcpp/rclcpp.hpp>
#include <rclcpp/qos_event.hpp>
#include <std_msgs/msg/string.hpp>
#include <geometry_msgs/msg/pose.hpp>
#include <tf2/LinearMath/Quaternion.h>
#include <tf2_ros/buffer.h>
#include <tf2_ros/transform_listener.h>
#include <tf2_geometry_msgs/tf2_geometry_msgs.h>

#include "hop_cpp/msg/hop.hpp"

class HopNode : public rclcpp::Node
{
public:
  HopNode()
  : Node("hop_node")
  {
    buffer_ = std::make_shared<tf2_ros::Buffer>(get_clock());
    listener_ = std::make_shared<tf2_ros::TransformListener>(*buffer_);
    pub_ = create_publisher<hop_cpp::msg::Hop>("hop", 10);
    sub_ = create_subscription<std_msgs::msg::String>(
      "chatter", 10, std::bind(&HopNode::on_chatter, this, std::placeholders::_1));
    pose_sub_ = create_subscription<geometry_msgs::msg::Pose>(
      "pose", 10, [this](const geometry_msgs::msg::Pose::SharedPtr msg) {
        tf2::Quaternion q;
        tf2::fromMsg(msg->orientation, q);
        RCLCPP_INFO(get_logger(), "yaw-ish %f", q.getZ());
      });
  }

private:
  void on_chatter(const std_msgs::msg::String::SharedPtr msg)
  {
    hop_cpp::msg::Hop out;
    out.note = msg->data;
    pub_->publish(out);
  }

  std::shared_ptr<tf2_ros::Buffer> buffer_;
  std::shared_ptr<tf2_ros::TransformListener> listener_;
  rclcpp::Publisher<hop_cpp::msg::Hop>::SharedPtr pub_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr sub_;
  rclcpp::Subscription<geometry_msgs::msg::Pose>::SharedPtr pose_sub_;
};

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<HopNode>();
  rclcpp::executors::StaticSingleThreadedExecutor exec;
  exec.add_node(node);
  exec.spin_some();
  rclcpp::shutdown();
  return 0;
}
