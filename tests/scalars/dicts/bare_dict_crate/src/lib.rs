use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct BareDictStruct {
    pub name: String,
    pub metadata: serde_json::Value,
}