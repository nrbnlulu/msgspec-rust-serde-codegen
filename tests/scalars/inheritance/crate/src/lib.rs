use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct InheritanceTypes {
    pub base: Base,
    pub derived: Derived,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Base {
    pub a: i64,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Derived {
    #[serde(flatten)]
    pub base: Base,
    pub b: String,
}