use vectors_types::VectorTypes;

#[tokio::main]
async fn main() {
    let port = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "8080".to_string());
    testcase_server::run_server::<VectorTypes>(&format!("127.0.0.1:{port}"))
        .await
        .unwrap();
}
