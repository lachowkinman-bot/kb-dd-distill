"""Synthetic fixture module with an intentional static signal (never executed)."""
import subprocess


def run_command(cmd: str):
    return subprocess.run(cmd, shell=True)
