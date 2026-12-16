#!/usr/bin/env bash
# Install the apt packages a CI job needs inside the osrf/ros:jazzy-desktop image.
#
#   install-ros-deps.sh build   # workspace build + colcon test + ROS-level checks
#   install-ros-deps.sh sim     # build + Gazebo Harmonic / Nav2 simulation checks
#
# apt mirrors drop connections now and then. Each attempt runs `update` and
# `install` together and the whole step is retried; if every attempt fails the
# script exits non-zero (a bare `for ...; do ... && break || sleep; done` loop
# exits 0 after the last failed attempt, which hides the real error).
set -euo pipefail

profile="${1:-}"

build_packages=(
  clang
  cppcheck
  python3-pip
  python3-colcon-common-extensions
  python3-pytest
  python3-yaml
  python3-jsonschema
  ros-jazzy-ament-cmake-gtest
  ros-jazzy-ros2-control
  ros-jazzy-ros2-controllers
  ros-jazzy-behaviortree-cpp
  ros-jazzy-nav2-msgs
)

sim_packages=(
  python3-pip
  python3-colcon-common-extensions
  python3-yaml
  python3-jsonschema
  ros-jazzy-ros2-control
  ros-jazzy-ros2-controllers
  ros-jazzy-behaviortree-cpp
  ros-jazzy-nav2-msgs
  ros-jazzy-navigation2
  ros-jazzy-nav2-bringup
  ros-jazzy-slam-toolbox
  ros-jazzy-ros-gz
  ros-jazzy-gz-ros2-control
  ros-jazzy-topic-tools
)

case "$profile" in
  build) packages=("${build_packages[@]}") ;;
  sim) packages=("${sim_packages[@]}") ;;
  *)
    echo "usage: $0 build|sim" >&2
    exit 2
    ;;
esac

export DEBIAN_FRONTEND=noninteractive

attempts=4
for attempt in $(seq 1 "$attempts"); do
  if apt-get update && apt-get install -y --no-install-recommends "${packages[@]}"; then
    echo "apt install ($profile) succeeded on attempt $attempt"
    exit 0
  fi
  echo "apt install ($profile) failed on attempt $attempt of $attempts" >&2
  if [ "$attempt" -lt "$attempts" ]; then
    sleep $((attempt * 15))
  fi
done

echo "apt install ($profile) failed after $attempts attempts" >&2
exit 1
