#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <message_filters/subscriber.h>
#include <message_filters/synchronizer.h>
#include <message_filters/sync_policies/approximate_time.h>
#include <tf2/LinearMath/Quaternion.h>

class SyncNode : public rclcpp::Node
{
public:
  SyncNode() : Node("sync")
  {
    left_.subscribe(this, "left", rmw_qos_profile_sensor_data);
    auto sub = create_subscription<sensor_msgs::msg::Image>(
      "img", 1, [this](const sensor_msgs::msg::Image::SharedPtr msg) {
        RCLCPP_INFO(get_logger(), "%u", msg->width);
      });
    (void)sub;
    if (err == tf2::TF2Error::LOOKUP_ERROR) {}
  }
  message_filters::Subscriber<sensor_msgs::msg::Image> left_;
  tf2::TF2Error err;
};
