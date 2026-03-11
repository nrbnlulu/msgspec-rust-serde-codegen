use axum::{
    extract::Json,
    http::StatusCode,
    routing::{get, post},
    Router,
};
use serde::{de::DeserializeOwned, Serialize};

/// Create a minimal axum app with a single endpoint that accepts and returns the testcase type.
///
/// The app exposes:
/// - GET /health - Health check endpoint
/// - POST /test-case - Accepts the testcase type and returns it back
pub fn create_app<T>() -> Router
where
    T: Serialize + DeserializeOwned + Send + Sync + 'static,
{
    Router::new()
        .route("/health", get(health::<T>))
        .route("/test-case", post(test_case::<T>))
}

async fn health<T>() -> StatusCode
where
    T: Serialize + DeserializeOwned + Send + Sync + 'static,
{
    StatusCode::OK
}

async fn test_case<T>(Json(payload): Json<T>) -> Json<T>
where
    T: Serialize + DeserializeOwned + Send + Sync + 'static,
{
    Json(payload)
}

/// Run the server on the specified address.
pub async fn run_server<T>(addr: &str) -> Result<(), Box<dyn std::error::Error>>
where
    T: Serialize + DeserializeOwned + Send + Sync + 'static,
{
    let app = create_app::<T>();
    let listener = tokio::net::TcpListener::bind(addr).await?;
    axum::serve(listener, app).await?;
    Ok(())
}
