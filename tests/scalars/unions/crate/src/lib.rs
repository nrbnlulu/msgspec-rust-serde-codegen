use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Container {
    pub item: FooBarBaz,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Foo {
    pub x: i64,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Bar {
    pub y: String,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
pub struct Baz {
    pub z: f64,
}

#[derive(Serialize, Deserialize, Debug, Clone)]
#[serde(tag = "type")]
pub enum FooBarBaz {
    #[serde(rename = "Foo")]
    Foo(Foo),
    #[serde(rename = "Bar")]
    Bar(Bar),
    #[serde(rename = "Baz")]
    Baz(Baz),
}