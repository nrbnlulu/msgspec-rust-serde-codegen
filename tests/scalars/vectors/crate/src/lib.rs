use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct VectorTypes {
    pub ints: Vec<i64>,
    pub floats: Vec<f64>,
    pub strings: Vec<String>,
    pub bools: Vec<bool>,
    pub colors: Vec<Color>,
    pub bases: Vec<Base>,
    pub deriveds: Vec<Derived>,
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

#[derive(Serialize, Deserialize, Debug, Clone, PartialEq)]
pub enum Color {
    #[serde(rename = "red")]
    Red,
    #[serde(rename = "blue")]
    Blue,
}