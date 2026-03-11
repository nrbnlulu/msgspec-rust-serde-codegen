use serde::{Deserialize, Serialize};
use serde_repr::{Deserialize_repr, Serialize_repr};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct EnumTypes {
    pub color: Color,
    pub status: Status,
}

#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub enum Color {
    #[serde(rename = "red yadayada")]
    Red,
    #[serde(rename = "blue")]
    Blue,
}

#[derive(Serialize_repr, Deserialize_repr, Debug, Clone, PartialEq)]
#[repr(i64)]
pub enum Status {
    Pending = 1,
    Done = 2,
}