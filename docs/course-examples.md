# Course examples

Collection of packages from ROS2 For Beginners course.

## ROS2 Setup

Compatible with Ubuntu 22.04 and ROS2 Humble Hawksbill.

### Add Repository

    sudo apt install software-properties-common
    sudo add-apt-repository universe
    sudo apt update && sudo apt install curl -y
    sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
    sudo apt update
    sudo apt upgrade


### Install ROS2 Humble Hawksbill

    sudo apt install ros-humble-desktop ros-dev-tools

### Add to ~/.bashrc

    # ROS
    source /opt/ros/humble/setup.bash
    source /usr/share/colcon_argcomplete/hook/colcon-argcomplete.bash

## Build

### Build all workspace packages or only one of them

    colcon build

    colcon build --packages-select my_robot_interfaces
    colcon build --packages-select my_robot_bringup
    colcon build --packages-select my_cpp_pkg
    colcon build --packages-select my_py_pkg --symlink-install
    colcon build --packages-select basic_robot --symlink-install

#### Build ArduPilot-Gazebo from sources

    (cd ./3rdparty/ardupilot_gazebo && mkdir -p build && cd build && cmake .. -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_POLICY_VERSION_MINIMUM=3.5 && make -j4)

### Add executable to path

    source ./install/local_setup.bash

### Run packages individually

    ros2 run my_cpp_pkg cpp_node
    ros2 run my_cpp_pkg robot_news_station
    ros2 run my_cpp_pkg smartphone
    ros2 run my_cpp_pkg number_publisher
    ros2 run my_cpp_pkg number_counter
    ros2 run my_cpp_pkg add_two_ints_server
    ros2 run my_cpp_pkg add_two_ints_client_no_oop
    ros2 run my_cpp_pkg add_two_ints_client
    ros2 run my_cpp_pkg number_counter_reset_caller
    ros2 run my_cpp_pkg hw_status_publisher
    ros2 run my_cpp_pkg battery
    ros2 run my_cpp_pkg led_panel

    ros2 run my_py_pkg py_node
    ros2 run my_py_pkg robot_news_station
    ros2 run my_py_pkg smartphone
    ros2 run my_py_pkg number_publisher
    ros2 run my_py_pkg number_counter
    ros2 run my_py_pkg add_two_ints_server
    ros2 run my_py_pkg add_two_ints_client_no_oop
    ros2 run my_py_pkg add_two_ints_client
    ros2 run my_py_pkg number_counter_reset_caller
    ros2 run my_py_pkg hw_status_publisher
    ros2 run my_py_pkg battery
    ros2 run my_py_pkg led_panel

### Launch

    ros2 launch my_robot_bringup robot_news_station.launch.py
    ros2 launch my_robot_bringup number_app.launch.py

# Debug

    gz topic -e -t /world/default/pose/info -n 1 | grep -A 12 'name: "Puma560"'

    gz service -s /world/empty/set_pose \
    --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean --timeout 1000 \
    --req 'name: "Puma560", position: {x: 1.0, y: 0.5, z: 0.0}'
