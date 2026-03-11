use serde::{Serialize, Deserialize};

#[derive(Serialize, Deserialize, Debug)]
pub struct BuiltinTypes {
    pub a_none: Option<()>,
    pub a_bool: bool,
    pub a_int: i64,
    pub a_float: f64,
    pub a_str: String,
    pub a_bytes: Vec<u8>,
}