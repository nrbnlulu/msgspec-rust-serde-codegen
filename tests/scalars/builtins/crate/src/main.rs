
use axum::{
    extract::Json,
    http::StatusCode,
    routing::{get, post},
    Router,
};
use builtins_server::BuiltinTypes;

#[tokio::main]
async fn main() {
    let app = Router::new()
        .route("/health", get(health))
        .route("/test-case", post(test_case));

    let listener = tokio::net::TcpListener::bind("127.0.0.1:51573").await.unwrap();
    axum::serve(listener, app).await.unwrap();
}

async fn health() -> StatusCode {
    StatusCode::OK
}

async fn test_case(Json(payload): Json<BuiltinTypes>) -> Json<BuiltinTypes> {
    Json(payload)
}
