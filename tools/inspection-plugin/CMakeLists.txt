cmake_minimum_required(VERSION 3.16)
project(inspection_ardupilot_plugin LANGUAGES CXX)

find_package(gz-sim8 REQUIRED)
find_package(RapidJSON REQUIRED)

# Build the rover plugin from the pinned upstream sources. The other upstream
# targets are camera / parachute plugins and are unused by this rover.
get_filename_component(plugin "${CMAKE_CURRENT_SOURCE_DIR}/../../3rdparty/ardupilot_gazebo" ABSOLUTE)
add_library(ArduPilotPlugin SHARED
  "${plugin}/src/ArduPilotPlugin.cc"
  "${plugin}/src/SocketUDP.cc"
  "${plugin}/src/Util.cc")
target_compile_features(ArduPilotPlugin PRIVATE cxx_std_17)
target_include_directories(ArduPilotPlugin PRIVATE "${plugin}/include" "${RAPIDJSON_INCLUDE_DIRS}")
target_link_libraries(ArduPilotPlugin PRIVATE gz-sim8::gz-sim8)
