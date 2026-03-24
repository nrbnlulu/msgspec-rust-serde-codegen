from __future__ import annotations

import enum
import types as builtin_types
import typing
from pathlib import Path
from typing import Any, Literal, get_args, get_origin, get_type_hints

import loguru
import minijinja
import msgspec
import msgspec.inspect as inspect

# ─── Context types ────────────────────────────────────────────────────────────


class BuiltinType(msgspec.Struct):
    ty: Literal["int", "str", "float", "bool", "bytes", "null"]
    is_optional: bool = False


class CustomType(msgspec.Struct):
    """A custom Rust type mapping for Python types not natively supported.

    Args:
        ty: The Rust type string to use (e.g., "chrono::DateTime<chrono::Utc>")
        use: The crate/module path for import tracking (e.g., "chrono")
    """

    ty: str
    use: str
    is_optional: bool = False


class ListType(msgspec.Struct):
    of_type: Any  # TypeNode
    is_optional: bool = False


class DictType(msgspec.Struct):
    key_type: Any  # TypeNode (typically str)
    value_type: Any  # TypeNode
    is_optional: bool = False


class SetType(msgspec.Struct):
    of_type: Any  # TypeNode
    is_optional: bool = False


class ObjectRefType(msgspec.Struct):
    name: str
    is_optional: bool = False


class EnumRefType(msgspec.Struct):
    name: str
    is_optional: bool = False


class TypeVarRef(msgspec.Struct):
    """A generic type parameter (T, U, …) inside a generic struct definition."""

    name: str
    is_optional: bool = False


class GenericRefType(msgspec.Struct):
    """A concrete generic struct instantiation, e.g. ``WithLocation[int]``."""

    name: str
    type_args: list[Any]  # TypeNode instances for each type argument
    is_optional: bool = False


class FieldDefinition(msgspec.Struct):
    f_name: str
    of_type: Any  # TypeNode
    is_flattened: bool = False


class ObjectType(msgspec.Struct):
    name: str
    fields: list[FieldDefinition]
    type_params: list[str] = []  # e.g. ["T", "U"] for generic structs


class EnumMember(msgspec.Struct):
    name: str  # Rust variant name (PascalCase)
    value: int | None = None  # for int enums
    rename: str | None = None  # for string enums: the serde rename value


class EnumType(msgspec.Struct):
    name: str
    members: list[EnumMember]
    is_int_enum: bool = False


class UnionVariant(msgspec.Struct):
    """A variant in a tagged union enum."""

    name: str  # Rust variant name (PascalCase)
    struct_name: str  # The Python/Rust struct name
    tag: str  # The tag value for this variant
    tag_field: str  # The tag field name (e.g., "type")


class UnionType(msgspec.Struct):
    """A tagged union of msgspec Struct types."""

    name: str
    variants: list[UnionVariant]
    tag_field: str  # Common tag field name for all variants
    is_optional: bool = False


type AllPossibleTypes = (
    EnumType
    | ObjectType
    | BuiltinType
    | ListType
    | SetType
    | DictType
    | CustomType
    | UnionType
    | TypeVarRef
    | GenericRefType
)


class CodegenContext(msgspec.Struct):
    crate_name: str
    structs: list[ObjectType]
    enums: list[EnumType]
    unions: list[UnionType]
    custom_types: dict[type, CustomType]


# ─── Type introspection ───────────────────────────────────────────────────────


def _resolve_type_alias(t: Any) -> Any:
    """Resolve PEP 695 type aliases (``type Url = str``) to their underlying type.

    Chains are fully unwrapped: ``type A = B``, ``type B = str`` → ``str``.
    """
    while isinstance(t, typing.TypeAliasType):
        t = t.__value__
    return t


def _to_pascal_case(s: str) -> str:
    return "".join(word.capitalize() for word in s.lower().split("_"))


def _is_union(t: Any) -> bool:
    return get_origin(t) is typing.Union or isinstance(t, builtin_types.UnionType)


def _build_union_type(
    types: tuple[type, ...],
    struct_name: str | None,
    field_name: str | None,
    is_optional: bool,
) -> UnionType:
    """Build a tagged union type from msgspec Struct types.

    All struct types must have tag=True to be used in a tagged union.
    """

    def _error(msg: str) -> ValueError:
        if struct_name and field_name:
            return ValueError(f"{msg} in {struct_name}.{field_name}")
        elif struct_name:
            return ValueError(f"{msg} in {struct_name}")
        return ValueError(msg)

    variants: list[UnionVariant] = []
    tag_field: str | None = None

    for t in types:
        if not (isinstance(t, type) and issubclass(t, msgspec.Struct)):
            raise _error(f"Union member {t} is not a msgspec.Struct")

        # Get type info from msgspec
        info = inspect.type_info(t)

        # Check if struct has a tag
        if not hasattr(info, "tag_field") or info.tag_field is None:
            raise _error(
                f"Struct {t.__name__} must have tag=True to be used in a union. "
                f"Define as: class {t.__name__}(msgspec.Struct, tag=True)"
            )

        # Validate all structs use the same tag field name
        if tag_field is None:
            tag_field = info.tag_field
        elif tag_field != info.tag_field:
            raise _error(
                f"Union members must share the same tag_field. "
                f"{t.__name__} uses '{info.tag_field}' but expected '{tag_field}'"
            )

        variants.append(
            UnionVariant(
                name=t.__name__,
                struct_name=t.__name__,
                tag=str(info.tag) if info.tag is not None else t.__name__,
                tag_field=info.tag_field,
            )
        )

    if tag_field is None:
        raise _error("No tagged structs found in union")

    # Generate a name for the union type
    union_name = "".join(v.name for v in variants)

    return UnionType(
        name=union_name,
        variants=variants,
        tag_field=tag_field,
        is_optional=is_optional,
    )


def _build_type_node(
    t: Any,
    custom_types: dict[type, CustomType] | None = None,
    struct_name: str | None = None,
    field_name: str | None = None,
) -> AllPossibleTypes:
    is_optional = False

    def _error(msg: str) -> ValueError:
        if struct_name and field_name:
            return ValueError(f"{msg} in {struct_name}.{field_name}")
        elif struct_name:
            return ValueError(f"{msg} in {struct_name}")
        return ValueError(msg)

    if _is_union(t):
        args = get_args(t)
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) < len(args):
            is_optional = True
        if len(non_none) == 0:
            return BuiltinType(ty="null", is_optional=True)
        if len(non_none) == 1:
            t = non_none[0]
        else:
            # Check if this is a union of msgspec Struct types (tagged union)
            all_structs = all(
                isinstance(a, type) and issubclass(a, msgspec.Struct) for a in non_none
            )
            if all_structs:
                return _build_union_type(
                    non_none,
                    struct_name,
                    field_name,
                    is_optional,
                )
            raise _error(
                f"Union with multiple non-None args not supported: {t}. "
                "For tagged unions, all types must be msgspec.Struct with tag=True"
            )

    # Resolve PEP 695 type aliases (type Url = str), checking custom_types first
    if isinstance(t, typing.TypeAliasType):
        if custom_types is not None and t in custom_types:
            custom_type = custom_types[t]
            return CustomType(
                ty=custom_type.ty, use=custom_type.use, is_optional=is_optional
            )
        t = _resolve_type_alias(t)

    if t is type(None):
        return BuiltinType(ty="null", is_optional=True)

    # Order matters: bool must come before int (bool is subclass of int)
    if t is bool:
        return BuiltinType(ty="bool", is_optional=is_optional)
    if t is int:
        return BuiltinType(ty="int", is_optional=is_optional)
    if t is float:
        return BuiltinType(ty="float", is_optional=is_optional)
    if t is str:
        return BuiltinType(ty="str", is_optional=is_optional)
    if t is bytes:
        return BuiltinType(ty="bytes", is_optional=is_optional)

    if get_origin(t) is list:
        args = get_args(t)
        inner = (
            _build_type_node(args[0], custom_types, struct_name, field_name)
            if args
            else BuiltinType(ty="str")
        )
        return ListType(of_type=inner, is_optional=is_optional)

    if t is set:
        loguru.logger.warning(
            f"Bare 'set' type detected in {struct_name}.{field_name if field_name else 'field'} - "
            "using String as element type fallback. Consider using set[T] for better type safety."
        )
        return SetType(of_type=BuiltinType(ty="str"), is_optional=is_optional)

    if get_origin(t) is set:
        args = get_args(t)
        inner = (
            _build_type_node(args[0], custom_types, struct_name, field_name)
            if args
            else BuiltinType(ty="str")
        )
        return SetType(of_type=inner, is_optional=is_optional)

    # Check for bare dict (dict without type parameters)
    if t is dict:
        loguru.logger.warning(
            f"Bare 'dict' type detected in {struct_name}.{field_name if field_name else 'field'} - "
            "using serde_json::Value as fallback. Consider using dict[K, V] for better type safety."
        )
        return CustomType(
            ty="serde_json::Value", use="serde_json", is_optional=is_optional
        )

    if get_origin(t) is dict:
        args = get_args(t)
        if len(args) >= 2:
            key_node = _build_type_node(args[0], custom_types, struct_name, field_name)
            value_node = _build_type_node(
                args[1], custom_types, struct_name, field_name
            )
        else:
            key_node = BuiltinType(ty="str")
            value_node = BuiltinType(ty="str")
        return DictType(
            key_type=key_node, value_type=value_node, is_optional=is_optional
        )

    if isinstance(t, type) and issubclass(t, enum.Enum):
        return EnumRefType(name=t.__name__, is_optional=is_optional)

    if isinstance(t, type) and issubclass(t, msgspec.Struct):
        return ObjectRefType(name=t.__name__, is_optional=is_optional)

    # Handle generic type parameter (T, U, …) inside a generic struct definition
    if isinstance(t, typing.TypeVar):
        return TypeVarRef(name=t.__name__, is_optional=is_optional)

    # Handle concrete generic instantiation, e.g. WithLocation[int]
    origin = get_origin(t)
    if origin is not None and isinstance(origin, type) and issubclass(origin, msgspec.Struct):
        type_args = [
            _build_type_node(arg, custom_types, struct_name, field_name)
            for arg in get_args(t)
        ]
        return GenericRefType(name=origin.__name__, type_args=type_args, is_optional=is_optional)

    # Check custom types - match by exact type
    if custom_types is not None and isinstance(t, type):
        if t in custom_types:
            custom_type = custom_types[t]
            return CustomType(
                ty=custom_type.ty, use=custom_type.use, is_optional=is_optional
            )

    raise _error(f"Unsupported type: {t}")


def _build_enum(cls: type) -> EnumType:
    is_int_enum = issubclass(cls, enum.IntEnum)
    members = []
    for member in cls:
        name = _to_pascal_case(member.name)
        if is_int_enum:
            members.append(EnumMember(name=name, value=int(member.value)))
        else:
            members.append(EnumMember(name=name, rename=str(member.value)))
    return EnumType(name=cls.__name__, members=members, is_int_enum=is_int_enum)


def _build_struct(
    cls: type, custom_types: dict[type, CustomType] | None = None
) -> ObjectType:
    fields: list[FieldDefinition] = []
    struct_name = cls.__name__

    # Find direct msgspec.Struct base (for inheritance flattening)
    base: type | None = None
    for b in cls.__bases__:
        if (
            b is not msgspec.Struct
            and isinstance(b, type)
            and issubclass(b, msgspec.Struct)
        ):
            base = b
            break

    if base is not None:
        # Check __orig_bases__ for a parameterized generic base, e.g. Foo[T]
        base_type_node: Any = ObjectRefType(name=base.__name__)
        for ob in getattr(cls, "__orig_bases__", ()):
            if get_origin(ob) is base:
                base_type_node = _build_type_node(ob, custom_types, struct_name, None)
                break
        fields.append(
            FieldDefinition(
                f_name=base.__name__.lower(),
                of_type=base_type_node,
                is_flattened=True,
            )
        )

    all_hints = get_type_hints(cls)
    base_hints = get_type_hints(base) if base is not None else {}
    own_hints = {k: v for k, v in all_hints.items() if k not in base_hints}

    for field_name, field_type in own_hints.items():
        fields.append(
            FieldDefinition(
                f_name=field_name,
                of_type=_build_type_node(
                    field_type, custom_types, struct_name, field_name
                ),
            )
        )

    type_params = [tp.__name__ for tp in getattr(cls, "__type_params__", ())]
    return ObjectType(name=cls.__name__, fields=fields, type_params=type_params)


def _collect_referenced_types(t: Any, visit: Any) -> None:
    t = _resolve_type_alias(t)
    if _is_union(t):
        for arg in get_args(t):
            if arg is not type(None):
                _collect_referenced_types(arg, visit)
        return
    if get_origin(t) is list:
        for arg in get_args(t):
            _collect_referenced_types(arg, visit)
        return
    if get_origin(t) is set:
        for arg in get_args(t):
            _collect_referenced_types(arg, visit)
        return
    if get_origin(t) is dict:
        for arg in get_args(t):
            _collect_referenced_types(arg, visit)
        return
    # Concrete generic instantiation, e.g. WithLocation[int]
    origin = get_origin(t)
    if origin is not None and isinstance(origin, type) and issubclass(origin, (msgspec.Struct, enum.Enum)):
        visit(origin)
        for arg in get_args(t):
            _collect_referenced_types(arg, visit)
        return
    if isinstance(t, type) and (
        issubclass(t, msgspec.Struct) or issubclass(t, enum.Enum)
    ):
        visit(t)


def _collect_referenced_types_with_unions(
    t: Any,
    visit_struct: Any,
    visit_union: Any,
) -> None:
    """Collect referenced types including unions."""
    t = _resolve_type_alias(t)
    if _is_union(t):
        args = get_args(t)
        non_none = [a for a in args if a is not type(None)]
        # Check if it's a tagged union of structs
        if len(non_none) > 1 and all(
            isinstance(a, type) and issubclass(a, msgspec.Struct) for a in non_none
        ):
            visit_union(t)
            return
        # Otherwise just recurse
        for arg in non_none:
            _collect_referenced_types_with_unions(arg, visit_struct, visit_union)
        return
    if get_origin(t) is list:
        for arg in get_args(t):
            _collect_referenced_types_with_unions(arg, visit_struct, visit_union)
        return
    if get_origin(t) is set:
        for arg in get_args(t):
            _collect_referenced_types_with_unions(arg, visit_struct, visit_union)
        return
    if get_origin(t) is dict:
        for arg in get_args(t):
            _collect_referenced_types_with_unions(arg, visit_struct, visit_union)
        return
    # Concrete generic instantiation, e.g. WithLocation[int]
    origin = get_origin(t)
    if origin is not None and isinstance(origin, type) and issubclass(origin, msgspec.Struct):
        visit_struct(origin)
        for arg in get_args(t):
            _collect_referenced_types_with_unions(arg, visit_struct, visit_union)
        return
    if isinstance(t, type) and issubclass(t, msgspec.Struct):
        visit_struct(t)
    if isinstance(t, type) and issubclass(t, enum.Enum):
        visit_struct(t)  # enums are handled by visit_struct's enum branch


def build_context(
    rust_crate_name: str,
    structs: list[type],
    custom_types: dict[type, CustomType] | None = None,
) -> CodegenContext:
    objects: list[ObjectType] = []
    enums: list[EnumType] = []
    unions: list[UnionType] = []
    visited_structs: set[type] = set()
    visited_unions: set[tuple[type, ...]] = set()

    def visit_struct(t: type) -> None:
        if t in visited_structs or t is msgspec.Struct:
            return
        visited_structs.add(t)

        if isinstance(t, type) and issubclass(t, enum.Enum):
            enums.append(_build_enum(t))
            return

        if isinstance(t, type) and issubclass(t, msgspec.Struct):
            # Visit base class first so it appears before derived in output
            for b in t.__bases__:
                if (
                    b is not msgspec.Struct
                    and isinstance(b, type)
                    and issubclass(b, msgspec.Struct)
                ):
                    visit_struct(b)
            objects.append(_build_struct(t, custom_types))
            # Visit types referenced in fields
            for hint_type in get_type_hints(t).values():
                _collect_referenced_types_with_unions(
                    hint_type, visit_struct, visit_union
                )

    def visit_union(t: type) -> None:
        """Visit a union type and build it."""
        args = get_args(t)
        non_none = tuple(a for a in args if a is not type(None))
        # Create a hashable key for deduplication
        union_key = tuple(sorted(id(a) for a in non_none))
        if union_key in visited_unions:
            return
        visited_unions.add(union_key)

        # Build the union type
        union_type = _build_union_type(non_none, None, None, False)
        unions.append(union_type)

        # Visit the struct types in the union
        for a in non_none:
            if isinstance(a, type) and issubclass(a, msgspec.Struct):
                visit_struct(a)

    for s in structs:
        visit_struct(s)

    return CodegenContext(
        crate_name=rust_crate_name,
        structs=objects,
        enums=enums,
        unions=unions,
        custom_types=custom_types or {},
    )


# ─── Hash tracking ────────────────────────────────────────────────────────────


def collect_types_needing_hash(ctx: CodegenContext) -> set[str]:
    """Find all named types (structs, enums, unions) that must derive Hash+Eq.

    A type needs Hash+Eq if it appears (directly or transitively) as the
    element type of a SetType field.
    """
    needs_hash: set[str] = set()

    def mark_node(node: Any) -> None:
        """Mark this type node as needing Hash+Eq and recurse into its fields."""
        if isinstance(node, (ObjectRefType, EnumRefType)):
            if node.name in needs_hash:
                return
            needs_hash.add(node.name)
            # Recurse into struct fields so their types are also marked
            for struct in ctx.structs:
                if struct.name == node.name:
                    for field in struct.fields:
                        mark_node(field.of_type)
        elif isinstance(node, UnionType):
            if node.name in needs_hash:
                return
            needs_hash.add(node.name)
            for variant in node.variants:
                needs_hash.add(variant.struct_name)
                for struct in ctx.structs:
                    if struct.name == variant.struct_name:
                        for field in struct.fields:
                            mark_node(field.of_type)
        elif isinstance(node, ListType):
            scan_node(node)
        elif isinstance(node, SetType):
            mark_node(node.of_type)
        elif isinstance(node, DictType):
            scan_node(node)
        # Scalars and CustomTypes already implement Hash in Rust

    def scan_node(node: Any) -> None:
        """Scan a type node for SetType usage without marking the node itself."""
        if isinstance(node, SetType):
            mark_node(node.of_type)
        elif isinstance(node, ListType):
            scan_node(node.of_type)
        elif isinstance(node, DictType):
            scan_node(node.key_type)
            scan_node(node.value_type)

    for struct in ctx.structs:
        for field in struct.fields:
            scan_node(field.of_type)

    return needs_hash


# ─── Template helpers ─────────────────────────────────────────────────────────


def rust_type(type_node: Any) -> str:
    base = _rust_type_base(type_node)
    if type_node.is_optional:
        return f"Option<{base}>"
    return base


def _rust_type_base(type_node: Any) -> str:
    if isinstance(type_node, BuiltinType):
        return {
            "int": "i64",
            "str": "String",
            "float": "f64",
            "bool": "bool",
            "bytes": "Vec<u8>",
            "null": "()",
        }[type_node.ty]
    if isinstance(type_node, CustomType):
        return type_node.ty
    if isinstance(type_node, ListType):
        return f"Vec<{rust_type(type_node.of_type)}>"
    if isinstance(type_node, SetType):
        return f"std::collections::HashSet<{rust_type(type_node.of_type)}>"
    if isinstance(type_node, DictType):
        key_ty = rust_type(type_node.key_type)
        value_ty = rust_type(type_node.value_type)
        return f"std::collections::HashMap<{key_ty}, {value_ty}>"
    if isinstance(type_node, UnionType):
        return type_node.name
    if isinstance(type_node, (ObjectRefType, EnumRefType)):
        return type_node.name
    if isinstance(type_node, TypeVarRef):
        return type_node.name
    if isinstance(type_node, GenericRefType):
        args_str = ", ".join(rust_type(arg) for arg in type_node.type_args)
        return f"{type_node.name}<{args_str}>"
    raise ValueError(f"Unknown type node: {type_node}")


def has_int_enums(enums: list[EnumType]) -> bool:
    return any(e.is_int_enum for e in enums)


def uses_serde_json(ctx: CodegenContext) -> bool:
    """Check if any struct field uses serde_json::Value."""
    for struct in ctx.structs:
        for field in struct.fields:
            if (
                isinstance(field.of_type, CustomType)
                and "serde_json" in field.of_type.ty
            ):
                return True
    return False


# ─── Code generation ──────────────────────────────────────────────────────────

_TEMPLATES_DIR = Path(__file__).parent / "templates"


def _make_env() -> minijinja.Environment:
    env = minijinja.Environment(loader=minijinja.load_from_path(str(_TEMPLATES_DIR)))
    return env


def generate(
    output_path: Path,
    rust_crate_name: str,
    structs: list[type],
    custom_types: dict[type, CustomType] | None = None,
) -> None:
    """Generate a Rust serde lib crate from msgspec Struct/Enum types.

    Args:
        output_path: Directory where the crate will be written.
        rust_crate_name: Name for the generated Rust crate.
        structs: List of msgspec Struct (or Enum) classes to generate types for.
        custom_types: Optional mapping of Python types to CustomType definitions.
            Use this to map Python types (like datetime) to custom Rust types.
            Example: {datetime: CustomType(ty="chrono::DateTime<chrono::Utc>", use="chrono")}
    """
    ctx = build_context(rust_crate_name, structs, custom_types)
    env = _make_env()

    src_dir = output_path / "src"
    src_dir.mkdir(parents=True, exist_ok=True)

    types_needing_hash = collect_types_needing_hash(ctx)

    lib_rs = env.render_template(
        "lib.rs.jinja",
        ctx=ctx,
        rust_type=rust_type,
        types_needing_hash=types_needing_hash,
    )
    (src_dir / "lib.rs").write_text(lib_rs)

    cargo_toml = env.render_template(
        "Cargo.toml.jinja",
        ctx=ctx,
        uses_serde_json=uses_serde_json,
    )
    (output_path / "Cargo.toml").write_text(cargo_toml)
