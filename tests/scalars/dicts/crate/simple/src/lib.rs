use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct DictTypes {
    pub str_to_int: std::collections::HashMap<String, i64>,
    pub str_to_str: std::collections::HashMap<String, String>,
    pub str_to_float: std::collections::HashMap<String, f64>,
}