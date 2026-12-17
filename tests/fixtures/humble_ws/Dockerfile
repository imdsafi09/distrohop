FROM ros:humble
ENV ROS_LOCALHOST_ONLY=1
ENV FASTRTPS_DEFAULT_PROFILES_FILE=/fastdds.xml
CMD ["bash", "-c", "ros2 bag record -a -x /camera/.*"]
