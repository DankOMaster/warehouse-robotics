from setuptools import find_packages, setup

package_name = "valtoryn_facility"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    package_data={
        "valtoryn_facility": ["dashboard/*", "digital_twin/*", "digital_twin/assets/*"]
    },
    include_package_data=True,
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    python_requires=">=3.10",
    extras_require={
        # Optional: only needed to run the VDA 5050 MQTT gateway against a
        # real broker (tests use a fake client and need nothing extra).
        "vda-mqtt": ["paho-mqtt>=2.0,<3.0"],
    },
    zip_safe=False,
    maintainer="Ram Bhogesara",
    maintainer_email="bhogesara.ram23@gmail.com",
    description="Valtoryn facility model, exporters, and fleet-coordination baseline.",
    license="AGPL-3.0-only",
    tests_require=["pytest"],
)
