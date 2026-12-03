from setuptools import find_packages, setup

package_name = 'airmouse_perception'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    extras_require={'test': ['pytest']},
    zip_safe=True,
    maintainer='ankita292006',
    maintainer_email='ankita292006@todo.todo',
    description='NIDAR sensor perception and processing package',
    license='MIT',
    entry_points={
        'console_scripts': [
            'perception_node = airmouse_perception.perception_node:main',
        ],
    },
)
