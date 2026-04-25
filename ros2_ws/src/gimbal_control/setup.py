from setuptools import find_packages, setup

package_name = 'gimbal_control'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/tracking_system.launch.py']),
        ('share/' + package_name + '/config', ['config/gimbal_params.yaml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='user',
    maintainer_email='user@example.com',
    description='ROS2 nodes for two-axis gimbal tracking and MCU serial communication.',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'tracking_controller = gimbal_control.tracking_controller_node:main',
            'serial_bridge = gimbal_control.serial_bridge_node:main',
            'demo_target_publisher = gimbal_control.demo_target_publisher:main',
        ],
    },
)
