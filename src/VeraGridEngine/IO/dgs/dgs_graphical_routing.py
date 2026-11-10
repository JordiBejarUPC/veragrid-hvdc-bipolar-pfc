"""Resolve graphical routing tags into exact DGS producer ports."""

from __future__ import annotations

import ast

from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit
from VeraGridEngine.IO.dgs.dgs_objects import BlkFrom, BlkGoto, BlkSig, IntGrf, IntGrfgroup, IntGrfnet


def build_graphical_node_scopes(circuit: DgsCircuit) -> dict[str, set[str]]:
    """Read diagram ownership through graphics and their parent containers.

    :param circuit: Parsed source including optional IntGrf/IntGrfnet sections.
    :return: Data-object FIDs mapped to their explicitly exported diagram scopes.
    """
    parents: dict[str, str] = dict()
    diagram_scopes: dict[str, str] = dict()
    group: IntGrfgroup
    graphic: IntGrf
    diagram: IntGrfnet
    for group in circuit.intgrfgroups:
        parents[group.ID] = str(group.fold_id or '')
    for graphic in circuit.intgrfs:
        parents[graphic.ID] = str(graphic.fold_id or '')
    for diagram in circuit.intgrfnets:
        parents[diagram.ID] = str(diagram.fold_id or '')
        if diagram.pDataFolder:
            diagram_scopes[diagram.ID] = str(diagram.pDataFolder).lstrip('#')
        else:
            pass
    result: dict[str, set[str]] = dict()
    for graphic in circuit.intgrfs:
        container: str = str(graphic.fold_id or '').lstrip('#')
        visited: set[str] = set()
        while container and container not in diagram_scopes and container not in visited:
            visited.add(container)
            container = parents.get(container, '').lstrip('#')
        scope: str | None = diagram_scopes.get(container, None)
        if scope is not None and graphic.pDataObj:
            result.setdefault(str(graphic.pDataObj).lstrip('#'), set()).add(scope)
        else:
            pass
    return result


def _reference_parameter_dependencies(values: list[float | str | None]) -> set[str] | None:
    """Read free symbols from exported parameter bindings without executing DSL.

    :param values: Literal or symbolic BlkRef parameter bindings.
    :return: Free parameter names, or None for an unsupported binding expression.
    """
    dependencies: set[str] = set()
    value: float | str | None
    for value in values:
        if isinstance(value, str) and value.strip():
            try:
                expression: ast.Expression = ast.parse(value.strip(), mode='eval')
            except SyntaxError:
                return None
            else:
                # Function identifiers are not parent parameters. Dotted source
                # references lack a local namespace contract and remain unowned.
                function_nodes: set[int] = set()
                node: ast.AST
                for node in ast.walk(expression):
                    if isinstance(node, ast.Attribute):
                        return None
                    elif isinstance(node, ast.Call):
                        if isinstance(node.func, ast.Name):
                            function_nodes.add(id(node.func))
                        else:
                            return None
                    else:
                        pass
                for node in ast.walk(expression):
                    if isinstance(node, ast.Name) and id(node) not in function_nodes:
                        dependencies.add(node.id)
                    else:
                        pass
        else:
            pass
    return dependencies


def build_graphical_reference_owners(circuit: DgsCircuit) -> dict[str, str]:
    """Infer a unique lexical owner from complete typed BlkRef bindings.

    Matching parameter, state and internal bindings against their own declaration
    categories avoids choosing by a common signal name or by partial overlap.
    Unbound references and multiple compatible definitions remain unresolved.

    :param circuit: Source definitions and their graphical reference bindings.
    :return: Reference FIDs whose exported bindings establish exactly one owner.
    """
    parameter_owners: dict[str, set[str]] = dict()
    state_owners: dict[str, set[str]] = dict()
    internal_owners: dict[str, set[str]] = dict()
    declarations: list[str]
    index: dict[str, set[str]]
    name: str
    for definition in circuit.blkdefs:
        for declarations, index in ((definition.params, parameter_owners),
                                    (definition.upper_limit_params, parameter_owners),
                                    (definition.lower_limit_params, parameter_owners),
                                    (definition.states, state_owners),
                                    (definition.internals, internal_owners)):
            for name in declarations:
                index.setdefault(name, set()).add(definition.ID)
    result: dict[str, str] = dict()
    for reference in circuit.blkrefs:
        parameters: set[str] = set()
        complete_parameters: bool = True
        values: list[float | str | None]
        for values in (reference.params, reference.upper_limit_params, reference.lower_limit_params):
            dependencies: set[str] | None = _reference_parameter_dependencies(values)
            if dependencies is None:
                complete_parameters = False
            else:
                parameters.update(dependencies)
        if not complete_parameters:
            pass
        elif not parameters and not reference.states and not reference.internals:
            pass
        else:
            candidates: set[str] | None = None
            bindings: set[str]
            for bindings, index in ((parameters, parameter_owners),
                                    (set(reference.states), state_owners),
                                    (set(reference.internals), internal_owners)):
                for name in bindings:
                    matches: set[str] = index.get(name, set())
                    if candidates is None:
                        candidates = set(matches)
                    else:
                        candidates.intersection_update(matches)
            if candidates is None:
                pass
            else:
                # The referenced definition supplies the child's own namespace,
                # not the containing macro's lexical binding context.
                candidates.discard(reference.typ_id)
                if len(candidates) == 1:
                    result[reference.ID] = next(iter(candidates))
                else:
                    pass
    return result


class DgsGraphicalRoutingResolver:
    """Follow routing wires without treating their labels as global aliases."""

    __slots__ = ('root_id', 'root_inputs', 'nodes', 'selected', 'incoming', 'gotos',
                 'scopes', 'adjacency', 'definitions', 'component_owners', 'outgoing', 'reference_owners')

    def __init__(self, circuit: DgsCircuit, root_id: str,
                 root_inputs: list[str], selected: set[str]) -> None:
        """Index exact wires and source ownership for one macro instance.

        :param circuit: Authoritative graphical source records.
        :param root_id: Current macro definition FID.
        :param root_inputs: Declared macro input ports in source order.
        :param selected: Nodes reached by the macro graph materializer.
        :return: None.
        """
        self.root_id: str = root_id
        self.root_inputs: list[str] = root_inputs
        self.selected: set[str] = selected
        self.nodes: dict[str, BlkFrom | BlkGoto] = dict()
        reader: BlkFrom
        writer: BlkGoto
        cable: BlkSig
        for reader in circuit.blkfroms:
            self.nodes[reader.ID] = reader
        for writer in circuit.blkgotos:
            self.nodes[writer.ID] = writer
        self.gotos: list[BlkGoto] = circuit.blkgotos
        self.incoming: dict[str, list[BlkSig]] = dict()
        self.outgoing: dict[str, list[BlkSig]] = dict()
        self.adjacency: dict[str, set[str]] = dict()
        for cable in circuit.blksigs:
            source: str = str(cable.pnodfrom or '').lstrip('#')
            target: str = str(cable.pnodto or '').lstrip('#')
            self.incoming.setdefault(target, list()).append(cable)
            self.outgoing.setdefault(source, list()).append(cable)
            if source and target:
                self.adjacency.setdefault(source, set()).add(target)
                self.adjacency.setdefault(target, set()).add(source)
            else:
                pass
        self.scopes: dict[str, set[str]] = build_graphical_node_scopes(circuit)
        self.definitions: set[str] = set(definition.ID for definition in circuit.blkdefs)
        self.component_owners: dict[str, set[str]] = dict()
        self.reference_owners: dict[str, str] = build_graphical_reference_owners(circuit)

    def _is_local(self, identifier: str, expected: set[str]) -> bool:
        """Reject foreign diagrams and components with another macro boundary.

        :param identifier: Candidate routing-node FID.
        :param expected: Explicit reader scopes or the current macro context.
        :return: Whether source evidence permits the candidate in this context.
        """
        declared: set[str] | None = self.scopes.get(identifier, None)
        if declared is not None:
            return len(declared & expected) > 0
        else:
            owners: set[str] | None = self.component_owners.get(identifier, None)
            if owners is None:
                reached: set[str] = set()
                frontier: list[str] = list((identifier,))
                owners = set()
                while frontier:
                    node: str = frontier.pop()
                    if node in reached:
                        pass
                    else:
                        reached.add(node)
                        reference_owner: str | None = self.reference_owners.get(node, None)
                        if reference_owner is not None:
                            owners.add(reference_owner)
                        else:
                            pass
                        diagram_owners: set[str] | None = self.scopes.get(node, None)
                        if diagram_owners is not None and len(diagram_owners) == 1:
                            owners.update(diagram_owners)
                        else:
                            pass
                        if node in self.definitions:
                            owners.add(node)
                        else:
                            frontier.extend(self.adjacency.get(node, set()) - reached)
                if len(owners) > 1:
                    raise ValueError(f'Graphical DGS component has conflicting macro owners {sorted(owners)} '
                                     f'at {identifier}; connected nodes: {sorted(reached)}')
                else:
                    # Cache the proven owner for every physically connected
                    # routing node, not just the reference supplying evidence.
                    for member in reached:
                        self.component_owners[member] = owners
            else:
                pass
            return len(owners) == 0 or owners.issubset(expected)

    def expand_selected_nodes(self) -> set[str]:
        """Reach disconnected producer components through proven routing paths.

        Ambiguous paths remain unresolved and are diagnosed when the executable
        consumer is connected. No nearest-name producer is guessed here.

        :return: Expanded macro nodes, including original boundary nodes.
        """
        changed: bool = True
        while changed:
            added: set[str] = set()
            identifier: str
            cable: BlkSig
            for identifier in tuple(self.selected):
                if identifier in self.nodes:
                    for cable in self.outgoing.get(identifier, list()):
                        if str(cable.pnodto or '').lstrip('#') in self.selected:
                            try:
                                resolved: BlkSig = self.resolve(cable)
                            except ValueError:
                                # The connection phase reports the exact path.
                                pass
                            else:
                                frontier: list[str] = list((str(resolved.pnodfrom or '').lstrip('#'),))
                                while frontier:
                                    reached: str = frontier.pop()
                                    if not reached or reached in self.selected or reached in added:
                                        pass
                                    elif not self._is_local(reached, set((self.root_id,))):
                                        pass
                                    else:
                                        added.add(reached)
                                        if reached in self.definitions:
                                            pass
                                        else:
                                            frontier.extend(self.adjacency.get(reached, set()) - added - self.selected)
                        else:
                            pass
                else:
                    pass
            changed = len(added) > 0
            self.selected.update(added)
        return self.selected

    def resolve(self, cable: BlkSig) -> BlkSig:
        """Replace a routed source with its actual producer and original port.

        :param cable: Cable whose destination and descriptive label remain intact.
        :return: Original cable or an independent resolved cable declaration.
        """
        current: BlkSig = cable
        visited: set[tuple[str, int]] = set()
        while str(current.pnodfrom or '').lstrip('#') in self.nodes:
            identifier: str = str(current.pnodfrom).lstrip('#')
            endpoint_key: tuple[str, int] = (identifier, int(current.inodfrom))
            if endpoint_key in visited:
                raise ValueError(f'Graphical DGS routing cycle in macro {self.root_id}: {sorted(visited)} -> {identifier}')
            else:
                visited.add(endpoint_key)
            node: BlkFrom | BlkGoto = self.nodes[identifier]
            candidates: list[BlkSig] = list()
            if isinstance(node, BlkFrom):
                expected: set[str] = set((self.root_id,))
                reader_scopes: set[str] = self.scopes.get(identifier, expected)
                if self.root_id not in reader_scopes:
                    raise ValueError(f'Graphical DGS From {identifier} belongs to another macro scope')
                else:
                    pass
                if not 0 <= int(current.inodfrom) < len(node.signals):
                    raise ValueError(f'Graphical DGS From {identifier} has an invalid signal port {current.inodfrom}')
                else:
                    tag: str = node.signals[int(current.inodfrom)].strip()
                writer: BlkGoto
                incoming: BlkSig
                for writer in self.gotos:
                    for incoming in self.incoming.get(writer.ID, list()):
                        # Older DGS exports omit sSig on Goto. In that case
                        # its incoming cable supplies the routed tag.
                        labels: list[str] = writer.signals
                        if len(labels) == 0:
                            labels = list((incoming.loc_name.strip(),))
                        else:
                            pass
                        if tag in labels and self._is_local(writer.ID, expected):
                            candidates.append(incoming)
                        else:
                            pass
                if len(candidates) == 0 and tag in self.root_inputs:
                    # A From may read a declared macro input directly. Its
                    # exact boundary port is evidence, unlike an arbitrary alias.
                    endpoint: BlkSig = BlkSig()
                    endpoint.pnodfrom = self.root_id
                    endpoint.inodfrom = self.root_inputs.index(tag)
                    endpoint.iconfrom = 1
                    candidates.append(endpoint)
                else:
                    pass
            else:
                candidates = self.incoming.get(identifier, list())
            if len(candidates) != 1:
                raise ValueError(f'Graphical DGS From/Goto route in macro {self.root_id} at {identifier} '
                                 f'has {len(candidates)} producers: {[item.ID for item in candidates]}')
            else:
                current = candidates[0]
                if not current.pnodfrom:
                    raise ValueError(f'Graphical DGS route {identifier} has a blank producer cable {current.ID}')
                else:
                    pass
        if current is cable:
            return cable
        else:
            if not self._is_local(str(current.pnodfrom).lstrip('#'), set((self.root_id,))):
                raise ValueError(f'Graphical DGS routed producer {current.pnodfrom} belongs to another macro scope')
            else:
                pass
            # Preserve source records for other macro instances and editor views.
            resolved: BlkSig = BlkSig()
            resolved.ID = cable.ID
            resolved.OP = cable.OP
            resolved.loc_name = cable.loc_name
            resolved.pnodto = cable.pnodto
            resolved.inodto = cable.inodto
            resolved.iconto = cable.iconto
            resolved.pnodfrom = current.pnodfrom
            resolved.inodfrom = current.inodfrom
            resolved.iconfrom = current.iconfrom
            return resolved
