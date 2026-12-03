from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'airmouse_bringup'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    extras_require={'test': ['pytest']},
    zip_safe=True,
    maintainer='ankita292006',
    maintainer_email='ankita292006@todo.todo',
    description='NIDAR ROS 2 system bringup package',
    license='MIT',
    entry_points={
        'console_scripts': [],
    },
)
