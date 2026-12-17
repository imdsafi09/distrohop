"""Humble-era rclpy code. CI runs it before and after `distrohop fix`."""
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.qos_event import SubscriptionEventCallbacks


def main():
    rclpy.init()
    node = Node('hop_check')
    qos = QoSProfile(depth=5, reliability=ReliabilityPolicy.RMW_QOS_POLICY_RELIABILITY_RELIABLE)
    node.create_subscription(
        __import__('std_msgs.msg', fromlist=['String']).String, 'chatter', lambda m: None, qos,
        event_callbacks=SubscriptionEventCallbacks())
    node.get_logger().warn('old-style warning still works')
    node.destroy_node()
    rclpy.shutdown()
    print('hop_check ok')


if __name__ == '__main__':
    main()
