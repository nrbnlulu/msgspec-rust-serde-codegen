
use axum::{
    extract::Json,
    http::StatusCode,
    routing::{get, post},
    Router,
};
use inheritance_server::{InheritanceTypes, Base, Derived};

#[tokio::main]
async fn main() {
    let app = Router::new()
        .route("/health", get(health))
        .route("/test-case", post(test_case));

    let listener = tokio::net::TcpListener::bind("127.0.0.1:37319").await.unwrap();
    axum::serve(listener, app).await.unwrap();
}

async fn health() -> StatusCode {
    StatusCode::OK
}

async fn test_case(Json(payload): Json<InheritanceTypes>) -> Json<InheritanceTypes> {
    Json(payload)
}
