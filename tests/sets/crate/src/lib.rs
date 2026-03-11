use serde::{Deserialize, Serialize};
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct SetTypes {
    pub ints: std::collections::HashSet<i64>,
    pub strs: std::collections::HashSet<String>,
    pub colors: std::collections::HashSet<Color>,
    pub points: std::collections::HashSet<Point>,
    pub tags: std::collections::HashSet<TagaTagb>,
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq, Eq, Hash)]
pub struct Point {
    pub x: i64,
    pub y: i64,
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq, Eq, Hash)]
pub struct TagA {
    pub value: i64,
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq, Eq, Hash)]
pub struct TagB {
    pub label: String,
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq, Eq, Hash)]
pub enum Color {
    #[serde(rename = "red")]
    Red,
    #[serde(rename = "blue")]
    Blue,
    #[serde(rename = "green")]
    Green,
}
#[derive(Serialize, Deserialize, Debug, Clone, PartialEq, Eq, Hash)]
#[serde(tag = "type")]
pub enum TagaTagb {
    #[serde(rename = "TagA")]
    Taga(TagA),
    #[serde(rename = "TagB")]
    Tagb(TagB),
}