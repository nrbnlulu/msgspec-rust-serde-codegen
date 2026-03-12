use serde::{Deserialize, Serialize};
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Profile {
    pub url: String,
    pub user_id: i64,
    pub status: Status,
    pub address: Address,
    pub maybe_url: Option<String>,
}
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Address {
    pub street: String,
    pub city: String,
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub enum Status {
    #[serde(rename = "active")]
    Active,
    #[serde(rename = "inactive")]
    Inactive,
}