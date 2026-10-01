from __future__ import annotations

from typing import cast, Optional, TYPE_CHECKING

from PySide6 import QtGui, QtWidgets
from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QScrollArea, QTableWidget, QTableWidgetItem, \
    QHBoxLayout, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from VeraGridEngine.Utils.Symbolic.block import Block
from VeraGridEngine.Utils.Symbolic.symbolic import Var

if TYPE_CHECKING:
    from VeraGrid.Gui.DynamicModelEditor.Editor.dynamic_block_editor import DynamicBlockEditorGUI
else:
    pass


def collect_block_tree(root_block: Block) -> list[Block]:
    """
    Collect one root block and all nested descendant blocks.

    :param root_block: Root block to traverse.
    :return: Flat block list in pre-order.
    """
    collected_blocks: list[Block] = list((root_block,))
    child_block: Block

    for child_block in root_block.children:
        collected_blocks.extend(collect_block_tree(root_block=child_block))

    return collected_blocks


def format_validation_block_label(block: Block) -> str:
    """
    Return one stable validation label for a block.

    :param block: Block to label.
    :return: User-facing label with the block name and uid suffix.
    """
    block_name: str = block.name if block.name else "Unnamed block"
    uid_suffix: str = str(block.uid)[-8:]
    return f"{block_name} [{uid_suffix}]"

def append_vars_to_name_uid_map(name_to_uids: dict[str, set[int]], vars_list: list[Var]) -> None:
    """
    Register one list of variables into the duplicate-name lookup map.

    :param name_to_uids: Mutable mapping from variable name to seen uid set.
    :param vars_list: Variables to register.
    :return: None.
    """
    var: Var
    for var in vars_list:
        uid_set: set[int] = name_to_uids.setdefault(var.name, set())
        uid_set.add(var.uid)

class ValidationRow:
    """
    Row of validation output associated with one block.
    """

    __slots__ = ("_block_label", "_details", "_ok", "_highlight_block")

    def __init__(self, block_label: str) -> None:
        """
        Build one validation row.

        :param block_label: Human-readable block label.
        :return: None.
        """
        self._block_label: str = block_label
        self._details: list[str] = list()
        self._ok: bool = False
        self._highlight_block: bool = False

    def get_block_label(self) -> str:
        """
        Return the user-facing block label.

        :return: Block label.
        """
        return self._block_label

    def get_details(self) -> list[str]:
        """
        Return the row detail lines.

        :return: Detail lines.
        """
        return self._details

    def add_detail(self, detail: str) -> None:
        """
        Append one validation detail line.

        :param detail: Detail text to append.
        :return: None.
        """
        self._details.append(detail)

    def is_ok(self) -> bool:
        """
        Return whether the row is informationally correct.

        :return: Stored row status.
        """
        return self._ok

    def set_highlight_block(self, val: bool) -> None:
        """
        Store whether the owning block should be highlighted.

        :param val: Whether to highlight the whole block.
        :return: None.
        """
        self._highlight_block = val

    def get_highlight_block(self) -> bool:
        """
        Return whether the owning block should be highlighted.

        :return: Block highlight flag.
        """
        return self._highlight_block

class ValidationSection:
    """
    Group of validation rows for one validation rule family.
    """

    __slots__ = ("_title", "_rows", "_first_column_title", "_show_issue_label")

    def __init__(self, title: str, first_column_title: str = "Block", show_issue_label: bool = True) -> None:
        """
        Build one validation section.

        :param title: Section title.
        :param first_column_title: First table-column title.
        :param show_issue_label: Whether to show the section issue summary label.
        :return: None.
        """
        self._title: str = title
        self._rows: list[ValidationRow] = list()
        self._first_column_title: str = first_column_title
        self._show_issue_label: bool = show_issue_label

    def get_title(self) -> str:
        """
        Return the section title.

        :return: Title text.
        """
        return self._title

    def get_rows(self) -> list[ValidationRow]:
        """
        Return the section rows.

        :return: Ordered validation rows.
        """
        return self._rows

    def get_first_column_title(self) -> str:
        """
        Return the first table-column title.

        :return: First column title.
        """
        return self._first_column_title

    def get_show_issue_label(self) -> bool:
        """
        Return whether the section should show its issue label.

        :return: Issue-label visibility flag.
        """
        return self._show_issue_label

    def get_or_create_row(self, block_label: str) -> ValidationRow:
        """Return the row for one block, creating it when absent.

        :param block_label: Display label identifying the validated block.
        :return: Existing or newly appended validation row.
        """
        row: ValidationRow
        for row in self._rows:
            if row.get_block_label() == block_label:
                return row
            else:
                pass

        new_row: ValidationRow = ValidationRow(block_label=block_label)
        self._rows.append(new_row)
        return new_row


class ValidationTraversalNode:
    """
    Recursive validation context for one block and its inherited mappings.
    """

    __slots__ = ("_block", "_effective_external_vars", "_children")

    def __init__(self, block: Block, effective_external_vars: set[Var]) -> None:
        """Create one node in the recursive validation context.

        :param block: Symbolic block represented by this traversal node.
        :param effective_external_vars: External variables inherited at this level.
        :return: None.
        """
        self._block: Block = block
        self._effective_external_vars: set[Var] = set(effective_external_vars)
        self._children: list[ValidationTraversalNode] = list()

    def get_block(self) -> Block:
        """Return the symbolic block represented by this node.

        :return: Traversal block.
        """
        return self._block

    def get_effective_external_vars(self) -> set[Var]:
        """Return external variables visible at this traversal level.

        :return: Effective external-variable set.
        """
        return self._effective_external_vars

    def get_children(self) -> list["ValidationTraversalNode"]:
        """Return the ordered child traversal nodes.

        :return: Child validation contexts.
        """
        return self._children

    def add_child(self, child_node: "ValidationTraversalNode") -> None:
        """Append one child validation context.

        :param child_node: Child context to append.
        :return: None.
        """
        self._children.append(child_node)


def collect_local_external_vars(block: Block) -> set[Var]:
    """
    Collect the local external-mapping variables defined on one block.

    :param block: Block to inspect.
    :return: Local external variables.
    """
    local_external_vars: set[Var] = set()
    mapped_var: Var | None
    for mapped_var in block.external_mapping.values():
        if isinstance(mapped_var, Var):
            local_external_vars.add(mapped_var)
        else:
            pass
    return local_external_vars


def build_validation_traversal_node(block: Block, inherited_external_vars: set[Var]) -> ValidationTraversalNode:
    """
    Build one recursive validation traversal node from the block hierarchy.

    :param block: Block to convert.
    :param inherited_external_vars: External variables visible from parent levels.
    :return: Recursive traversal node.
    """
    effective_external_vars: set[Var] = set(inherited_external_vars)
    local_external_vars: set[Var] = collect_local_external_vars(block=block)
    effective_external_vars.update(local_external_vars)

    node: ValidationTraversalNode = ValidationTraversalNode(
        block=block,
        effective_external_vars=set(effective_external_vars),
    )

    child_block: Block
    for child_block in block.children:
        child_node: ValidationTraversalNode = build_validation_traversal_node(
            block=child_block,
            inherited_external_vars=set(effective_external_vars),
        )
        node.add_child(child_node=child_node)

    return node


def collect_validation_traversal_list(root_node: ValidationTraversalNode) -> list[ValidationTraversalNode]:
    """
    Flatten one recursive validation traversal tree.

    :param root_node: Root traversal node.
    :return: Flat traversal-node list.
    """
    flat_nodes: list[ValidationTraversalNode] = list((root_node,))
    child_node: ValidationTraversalNode
    for child_node in root_node.get_children():
        flat_nodes.extend(collect_validation_traversal_list(root_node=child_node))
    return flat_nodes


def add_validation_detail(section: ValidationSection, block_label: str, detail: str) -> None:
    """
    Append one formatted validation detail to a section.

    :param section: Mutable validation section.
    :param block_label: Human-readable block identifier.
    :param detail: One validation detail for that block.
    :return: None.
    """
    row: ValidationRow = section.get_or_create_row(block_label=block_label)
    row.add_detail(detail=detail)


class ValidationSectionDialog(QDialog):
    """
    Dialog showing model-consistency results grouped by validation section.
    """

    __slots__ = ("_section_results", "_show_issues_button")

    def __init__(self, section_results: list[ValidationSection], parent: Optional[QtWidgets.QWidget] = None) -> None:
        """
        Build one validation-results dialog.

        :param section_results: Ordered validation sections to render.
        :param parent: Optional parent widget.
        :return: None.
        """
        super().__init__(parent)
        self._section_results: list[ValidationSection] = section_results
        self.setWindowTitle("Model Consistency Validation")
        self.resize(860, 620)

        layout: QVBoxLayout = QVBoxLayout(self)
        # The outer layout keeps the scroll area and the close button compact so
        # the report can fit more validation content before requiring scrolling.
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        scroll_area: QScrollArea = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        layout.addWidget(scroll_area)

        scroll_widget: QWidget = QWidget(scroll_area)
        scroll_area.setWidget(scroll_widget)
        scroll_layout: QVBoxLayout = QVBoxLayout(scroll_widget)
        # The inner layout uses tight spacing so each section title stays visually
        # attached to its content and the full report is denser to read.
        scroll_layout.setContentsMargins(6, 6, 6, 6)
        scroll_layout.setSpacing(2)

        intro_label: QLabel = QLabel(
            "Run an informational validation of the edited model structure, mappings, initialization, and port connectivity. "
            "This check reports issues but does not block saving the model."
        )
        intro_label.setWordWrap(True)
        scroll_layout.addWidget(intro_label)
        scroll_layout.addSpacing(2)

        section: ValidationSection
        for section in self._section_results:
            self._add_section_widget(layout=scroll_layout, section=section)

        # Keep the compact validation rows anchored to the top of the scroll
        # area so extra dialog height becomes empty space below the sections.
        scroll_layout.addStretch(1)

        button_box: QDialogButtonBox = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok, self)
        self._show_issues_button: QtWidgets.QPushButton = button_box.addButton(
            "Show Issues",
            QDialogButtonBox.ButtonRole.ActionRole,
        )
        self._show_issues_button.setToolTip("Show issues in the model")
        self._show_issues_button.setEnabled(self._has_any_issue_rows())
        self._show_issues_button.clicked.connect(self._show_issues_in_model)
        button_box.accepted.connect(self.accept)
        layout.addWidget(button_box)

    def _add_section_widget(self, layout: QVBoxLayout, section: ValidationSection) -> None:
        """
        Append one rendered validation section to the dialog layout.

        :param layout: Parent vertical layout receiving the widgets.
        :param section: Validation section to render.
        :return: None.
        """
        rows: list[ValidationRow] = section.get_rows()
        has_issues: bool = len(rows) > 0
        section_header_widget: QWidget = QWidget(self)
        section_header_layout: QHBoxLayout = QHBoxLayout(section_header_widget)
        title_background_color: QColor = section_header_widget.palette().color(QtGui.QPalette.ColorRole.Button)

        # The header row must stay compact and use the active Qt theme background
        # so the collapsed state visually matches the dynamic-editor toolbar style.
        section_header_layout.setContentsMargins(0, 0, 0, 0)
        section_header_layout.setSpacing(0)
        section_header_widget.setStyleSheet(
            f"background-color: {title_background_color.name()}; color: #173042;"
        )
        section_header_widget.setMinimumHeight(0)
        section_header_widget.setMaximumHeight(24)

        # The left control owns the expand/collapse state and shows the section
        # title using the standard Qt arrow affordance.
        title_button: QToolButton = QToolButton(section_header_widget)
        title_button.setText(section.get_title())
        title_button.setCheckable(True)
        title_button.setChecked(False)
        title_button.setArrowType(Qt.ArrowType.RightArrow)
        title_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        title_button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        title_button.setContentsMargins(2, 0, 2, 0)
        title_button.setMinimumHeight(16)
        title_button.setMaximumHeight(20)
        title_button.setStyleSheet(
            "border: none; background: transparent; color: #173042; padding-top: 0px; padding-bottom: 0px;"
        )

        # The right status text keeps the collapsed overview readable without
        # requiring the user to expand every validation section.
        status_summary_label: QLabel = QLabel(section_header_widget)
        if has_issues:
            status_summary_label.setText("Issues found")
            status_summary_label.setStyleSheet("color: #b42318; background: transparent;")
        else:
            status_summary_label.setText("All good")
            status_summary_label.setStyleSheet("color: #027a48; background: transparent;")
        status_summary_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        status_summary_label.setContentsMargins(0, 0, 2, 0)
        status_summary_label.setMinimumHeight(16)
        status_summary_label.setMaximumHeight(20)

        section_header_layout.addWidget(title_button)
        section_header_layout.addWidget(status_summary_label)
        layout.addWidget(section_header_widget)

        # The content widget starts collapsed and is toggled only from the header
        # control so the report opens as a compact section summary list.
        section_content_widget: QWidget = QWidget(self)
        section_content_layout: QVBoxLayout = QVBoxLayout(section_content_widget)
        section_content_layout.setContentsMargins(0, 0, 0, 0)
        section_content_layout.setSpacing(0)
        section_content_widget.setVisible(False)

        if len(rows) == 0:
            # A successful section already exposes its status in the collapsed
            # header summary, so the expanded body stays empty instead of
            # repeating the same message.
            pass
        else:
            if section.get_show_issue_label():
                # The warning label is kept, but spacing is reduced so the table is
                # still visible together with the section title in normal cases.
                warning_label: QLabel = QLabel("Issues found in this section")
                warning_label.setStyleSheet("color: #b42318;")
                warning_label.setContentsMargins(4, 0, 4, 0)
                section_content_layout.addWidget(warning_label)
            else:
                pass

            table_widget: QTableWidget = QTableWidget(self)
            table_widget.setColumnCount(2)
            table_widget.setHorizontalHeaderLabels(list((section.get_first_column_title(), "Details",)))
            table_widget.setRowCount(len(rows))
            table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table_widget.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
            table_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            table_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            table_widget.verticalHeader().setVisible(False)
            table_widget.horizontalHeader().setStretchLastSection(True)
            table_widget.setContentsMargins(0, 0, 0, 0)
            table_widget.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
            table_widget.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)

            row_index: int = 0
            row: ValidationRow
            for row in rows:
                details_text: str = "\n".join(row.get_details())
                block_item: QTableWidgetItem = QTableWidgetItem(row.get_block_label())
                detail_item: QTableWidgetItem = QTableWidgetItem(details_text)
                if row.is_ok():
                    ok_brush: QtGui.QBrush = QtGui.QBrush(QColor("#027a48"))
                    block_item.setForeground(ok_brush)
                    detail_item.setForeground(ok_brush)
                else:
                    error_brush: QtGui.QBrush = QtGui.QBrush(QColor("#b42318"))
                    block_item.setForeground(error_brush)
                    detail_item.setForeground(error_brush)

                table_widget.setItem(row_index, 0, block_item)
                table_widget.setItem(row_index, 1, detail_item)
                row_index = row_index + 1

            table_widget.resizeRowsToContents()
            table_widget.setMinimumHeight(
                table_widget.verticalHeader().length() + table_widget.horizontalHeader().height() + 8)
            table_widget.setMaximumHeight(
                table_widget.verticalHeader().length() + table_widget.horizontalHeader().height() + 8)
            section_content_layout.addWidget(table_widget)

        title_button.toggled.connect(section_content_widget.setVisible)
        title_button.toggled.connect(self._update_section_toggle_arrow)
        layout.addWidget(section_content_widget)
        layout.addSpacing(1)

    def get_section_results(self) -> list[ValidationSection]:
        """
        Return the rendered validation sections.

        :return: Ordered validation sections.
        """
        return self._section_results

    def _has_any_issue_rows(self) -> bool:
        """
        Return whether the dialog contains at least one issue row.

        :return: ``True`` when any section contains one issue row.
        """
        section: ValidationSection

        # The action button is only useful when the validation pipeline found at
        # least one row that can be projected back onto the visible scene.
        for section in self._section_results:
            if len(section.get_rows()) > 0:
                return True
            else:
                pass

        return False

    def _update_section_toggle_arrow(self, expanded: bool) -> None:
        """
        Update one section-header arrow to match its expanded state.

        :param expanded: Whether the controlled section content is visible.
        :return: None.
        """
        sender_button: QObject | None = self.sender()

        # The slot is shared by all section buttons, so the sender must be
        # resolved and checked before mutating the arrow visual state.
        if isinstance(sender_button, QToolButton):
            if expanded:
                sender_button.setArrowType(Qt.ArrowType.DownArrow)
            else:
                sender_button.setArrowType(Qt.ArrowType.RightArrow)
        else:
            pass

    def _show_issues_in_model(self) -> None:
        """
        Request issue highlighting on the owning dynamic editor.

        :return: None.
        """
        # Construction is owned by the dynamic editor. A typed cast keeps the
        # validation module independent from the editor's runtime import cycle.
        parent_widget: DynamicBlockEditorGUI | None = cast("DynamicBlockEditorGUI | None", self.parent())

        if parent_widget is not None:
            parent_widget.show_validation_issues_in_model(section_results=self.get_section_results())
            self.accept()
        else:
            pass

def build_validation_row_highlight_metadata(section_results: list[ValidationSection]) -> None:
    """
    Mark every reported validation row for block-level scene highlighting.

    :param section_results: Validation sections to annotate.
    :return: None.
    """
    section: ValidationSection
    for section in section_results:
        row: ValidationRow
        for row in section.get_rows():
            # Every remaining validation section reports block-level issues.
            row.set_highlight_block(val=True)