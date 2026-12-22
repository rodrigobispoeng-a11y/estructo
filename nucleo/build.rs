// IU.F163: compila o Clipper 6.4.2 do pyclipper (clipper/) junto com o núcleo. Sem `-ffast-math` e sem FMA (o cc não
// liga nenhum dos dois): as contas em ponto flutuante do Clipper saem como as do pyclipper.
fn main() {
    println!("cargo:rerun-if-changed=clipper/clipper.cpp");
    println!("cargo:rerun-if-changed=clipper/clipper.hpp");
    println!("cargo:rerun-if-changed=clipper/ponte.cpp");
    cc::Build::new()
        .cpp(true)
        .file("clipper/clipper.cpp")
        .file("clipper/ponte.cpp")
        .include("clipper")
        .warnings(false)
        .compile("estructo_clipper");
}
