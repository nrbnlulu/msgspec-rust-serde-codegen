use serde::{Deserialize, Serialize};
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Container {
    pub coord_item: WithMeta<Coord>,
    pub int_item: WithMeta<i64>,
    pub str_item: WithMeta<String>,
    pub pair: Pair<i64, String>,
    pub optional_item: Option<WithMeta<Coord>>,
}
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct WithMeta<T> {
    pub meta: String,
    pub node: T,
}
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Coord {
    pub lat: f64,
    pub lng: f64,
}
#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Pair<A, B> {
    pub first: A,
    pub second: B,
}