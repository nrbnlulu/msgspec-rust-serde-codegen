use serde::{Deserialize, Serialize};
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
#[derive(Debug, Clone, Copy, PartialEq)]
#[repr(i64)]
pub enum Status {
    Pending = 1,
    Done = 2,
}

impl serde::Serialize for Status {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: serde::Serializer,
    {
        serializer.serialize_i64(*self as i64)
    }
}

impl<'de> serde::Deserialize<'de> for Status {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: serde::Deserializer<'de>,
    {
        let value = i64::deserialize(deserializer)?;
        match value {
            1 => Ok(Self::Pending),
            2 => Ok(Self::Done),
            other => Err(serde::de::Error::custom(format!("unknown Status value: {}", other))),
        }
    }
}