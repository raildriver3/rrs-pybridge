set (TARGET pybridge)

project (${TARGET})

set(CMAKE_AUTOMOC ON)
set(CMAKE_AUTORCC ON)
set(CMAKE_AUTOUIC ON)

set (LIBRARY_OUTPUT_PATH "../../../plugins")
set (CMAKE_SHARED_MODULE_PREFIX "")

add_definitions(-DDEVICE_LIB)

find_package(Qt6 COMPONENTS Xml REQUIRED)
find_package(Qt6 COMPONENTS Network REQUIRED)

file (GLOB INCLUDES "./include/*.h")
file (GLOB SOURCES  "./src/*.cpp")

add_library (${TARGET} MODULE ${SOURCES} ${INCLUDES})

target_include_directories (${TARGET} PRIVATE ./include/)
target_include_directories (${TARGET} PRIVATE ../../libJournal/include)

target_link_libraries (${TARGET} Qt6::Xml)
target_link_libraries (${TARGET} Qt6::Network)
target_link_libraries (${TARGET} physics)
target_link_libraries (${TARGET} device)
target_link_libraries (${TARGET} filesystem)
target_link_libraries (${TARGET} Journal)
target_link_libraries (${TARGET} CfgReader)
