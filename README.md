### msgpsec-rust-serde-codegen

A mapper that collects msgspec structs and generates serde compatible rust types.

### Mapper rules

| Python Type | Rust Type (Serde) |
| :---------- | :---------------- |
| `None`      | `Option<T>`       |
| `bool`      | `bool`            |
| `int`       | `i64`             |
| `float`     | `f64`             |
| `str`       | `String`          |
| `bytes`     | `Vec<u8>`         |
| `list`      | `Vec<T>`          |
| `tuple`     | `(T1, T2, ...)`   |
| `dict`      | `HashMap<K, V>`   |
| `set`       | `HashSet<T>`      |

since rust doesn't support inheritance structs like this

```py
class Base(msgspec.Struct):
	a: int

class Derived(Base):
	b: str
```

will be mapped to

```rust
#[derive(Serialize, Deserialize)]
pub struct Base {
	a: i64,
}

pub struct Derived {
	#[serde(flatten)]
	base: Base,

	b: String,
}
```

enums

```py
class Color(enum.Enum):
    RED = "red yadayada"
    BLUE = "blue"


class StrictMixed(enum.Enum):
    ID100 = 100
    ID200 = 200
    LEGACY = "legacy"

# Or using msgspec with a Union of Literals for even stricter validation
StrictMixedType = Literal[100, 200, "legacy"]
```

mapped to

```rust
use serde::{Serialize, Deserialize};

#[derive(Serialize, Deserialize, Debug, PartialEq)]
pub enum Color {
    #[serde(rename = "red yadayada")]
    Red,
    
    #[serde(rename = "blue")]
    Blue,
}

#[derive(Serialize, Deserialize, Debug)]
#[serde(untagged)]
pub enum StrictMixed {
    /// Matches the literal integer 100
    #[serde(deserialize_with = "deserialize_100", serialize_with = "serialize_100")]
    Id100,
    
    /// Matches the literal integer 200
    #[serde(deserialize_with = "deserialize_200", serialize_with = "serialize_200")]
    Id200,
    
    /// Matches the literal string "legacy"
    #[serde(rename = "legacy")]
    Legacy,
}
```

### Development

- use the `ty` tool for type checking
- pytest for testing
- minijinja for template rendering
