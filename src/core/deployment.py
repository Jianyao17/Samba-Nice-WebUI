from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DeploymentProfile(str, Enum):
    """
    Deployment profiles supported by the WebUI.
    """

    HOST = "host"
    DOCKER = "docker"


@dataclass(frozen=True)
class ProfileCapabilities:
    """
    Feature capabilities derived from a deployment profile.
    """

    profile: DeploymentProfile

    @property
    def user_management(self) -> bool:
        """
        Whether Samba user and group management are available.
        """
        return self.profile is DeploymentProfile.HOST

    @property
    def daemon_control(self) -> bool:
        """
        Whether daemon status and manual SIGHUP reload are available.
        """
        return self.profile is DeploymentProfile.HOST

    @property
    def config_writer_only(self) -> bool:
        """
        Whether the WebUI only writes configuration for host-side reload.
        """
        return self.profile is DeploymentProfile.DOCKER


def capabilities_for(profile: DeploymentProfile) -> ProfileCapabilities:
    """
    Build the capability object for the given deployment profile.
    """
    return ProfileCapabilities(profile=profile)
