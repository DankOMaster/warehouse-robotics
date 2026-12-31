#include <filesystem>
#include <string>
#include <vector>

#include "gtest/gtest.h"
#include "rclcpp/rclcpp.hpp"

namespace
{
int shutdown_calls = 0;
int spin_calls = 0;
}  // namespace

namespace rclcpp
{

// Replace shutdown only in this test executable, recording calls without touching ROS state.
// Fixture cleanup shuts down the context separately so even a missing production call is isolated.
bool shutdown(Context::SharedPtr, const std::string &)
{
  ++shutdown_calls;
  return true;
}

// Return from the real disabled-autostart branch deterministically; Python tests cover SIGINT.
// The shutdown replacement leaves ROS active, so assert here to catch premature cleanup.
void spin(Node::SharedPtr)
{
  EXPECT_EQ(shutdown_calls, 0);
  ++spin_calls;
}

}  // namespace rclcpp

// The test target renames the production main so GoogleTest can call it in the same process.
int task_executor_program_main(int argc, char ** argv);

class ExecutorCleanupTest : public testing::Test
{
protected:
  // Close the real context after assertions because the test replaces the shutdown function.
  void TearDown() override
  {
    rclcpp::contexts::get_global_default_context()->shutdown("test cleanup");
    rclcpp::uninstall_signal_handlers();
  }

  // Run the production entry point with mutable ROS arguments and a fresh call count.
  int run_executor(std::vector<std::string> arguments)
  {
    shutdown_calls = 0;
    spin_calls = 0;
    std::vector<char *> argv;
    for (auto & argument : arguments) {
      argv.push_back(argument.data());
    }

    const int argc = static_cast<int>(argv.size());
    argv.push_back(nullptr);
    return task_executor_program_main(argc, argv.data());
  }
};

// A valid tree with autostart disabled must return from spin and explicitly request cleanup.
TEST_F(ExecutorCleanupTest, CallsShutdownAfterDisabledAutostart)
{
  // Reuse the existing tree without ticking it, so no navigation server or hardware is needed.
  const auto tree = std::filesystem::path(__FILE__).parent_path().parent_path() /
    "bt/ref_amr_mission.xml";
  EXPECT_EQ(
    run_executor(
      {"test_executor", "--ros-args", "-p", "tree_xml:=" + tree.string(), "-p", "autostart:=false"}),
    0);
  EXPECT_EQ(spin_calls, 1);
  EXPECT_EQ(shutdown_calls, 1);
}

// Missing tree configuration returns 1 and still invokes the explicit cleanup function once.
TEST_F(ExecutorCleanupTest, CallsShutdownAfterMissingTree)
{
  EXPECT_EQ(run_executor({"test_executor", "--ros-args", "-p", "autostart:=false"}), 1);
  EXPECT_EQ(shutdown_calls, 1);
}

// Malformed XML reaches the executor's tree-loading error return and still invokes cleanup.
TEST_F(ExecutorCleanupTest, CallsShutdownAfterTreeLoadingError)
{
  // This tracked C++ source is readable but is not XML, so the parser deterministically fails.
  const std::string tree_parameter = std::string("tree_xml:=") + __FILE__;
  EXPECT_EQ(
    run_executor({"test_executor", "--ros-args", "-p", tree_parameter, "-p", "autostart:=false"}),
    2);
  EXPECT_EQ(shutdown_calls, 1);
}

// An integer spelling conflicts with the double parameter and reaches the entry-point catch.
TEST_F(ExecutorCleanupTest, CallsShutdownAfterExecutionException)
{
  EXPECT_EQ(run_executor({"test_executor", "--ros-args", "-p", "loop_rate_hz:=0"}), 1);
  EXPECT_EQ(shutdown_calls, 1);
}
