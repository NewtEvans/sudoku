"""The game screen."""

import flet as ft


def main(page: ft.Page) -> None:
    page.title = "Sudoku"


def run() -> None:
    ft.run(main)
