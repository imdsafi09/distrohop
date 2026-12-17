import warnings

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from rclpy.qos_event import SubscriptionEventCallbacks


class Talker(Node):
    def __init__(self):
        super().__init__('talker')
        self.declare_parameter('rate')
        self.declare_parameter('name', 'x')
        qos = QoSProfile(depth=10,
                         reliability=ReliabilityPolicy.RMW_QOS_POLICY_RELIABILITY_BEST_EFFORT)
        self.get_logger().warn('starting')  # logger.warn is gone in Lyrical
        warnings.warn('this is Python warnings, not a logger')
        # self.get_logger().warn('commented out')
        self.qos = qos


def main():
    rclpy.init()
    rclpy.spin(Talker())
