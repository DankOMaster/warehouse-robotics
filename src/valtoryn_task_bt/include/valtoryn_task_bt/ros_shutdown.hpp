#pragma once

#include "rclcpp/rclcpp.hpp"

namespace valtoryn_task_bt
{

// Shut down the global ROS context; usable directly or as a no-argument cleanup callback.
// ROS cleanup exceptions propagate to the caller, as with a direct rclcpp::shutdown() call.
inline void shutdown_ros()
{
  rclcpp::shutdown();
}

}  // namespace valtoryn_task_bt
