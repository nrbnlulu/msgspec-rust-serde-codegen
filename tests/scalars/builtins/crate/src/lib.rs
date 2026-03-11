use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct BuiltinTypes {
    pub a_bool: bool,
    pub a_int: i64,
    pub a_float: f64,
    pub a_str: String,
    pub a_bytes: Vec<u8>,
    pub a_none: Option<()>,
}