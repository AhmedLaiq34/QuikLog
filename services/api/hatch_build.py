"""Include the shared PostgreSQL migrations when building from the checkout."""
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class MigrationBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        project = Path(self.root)
        destination = "qwiklog/platform/migrations"
        if not (project / destination).is_dir():
            # A source distribution already has the SQL inside the package.
            migrations = project.parents[1] / "db" / "migrations"
            build_data["force_include"][str(migrations)] = destination
