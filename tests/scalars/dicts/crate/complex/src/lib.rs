use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct DictWithComplexTypes {
    pub str_to_list: std::collections::HashMap<String, Vec<i64>>,
    pub str_to_object: std::collections::HashMap<String, Item>,
    pub str_to_enum: std::collections::HashMap<String, Status>,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Item {
    pub name: String,
    pub value: i64,
}

#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub enum Status {
    #[serde(rename = "active")]
    Active,
    #[serde(rename = "inactive")]
    Inactive,
    #[serde(rename = "pending")]
    Pending,
}