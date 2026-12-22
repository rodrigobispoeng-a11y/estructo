// IU.F163 (22/12/2026): ponte em C do Clipper 6.4.2 (Angus Johnson, Boost Software License 1.0) para o núcleo em Rust.
// clipper.cpp e clipper.hpp são os arquivos do pyclipper 1.3.0.post6 (src/), sem mudança: o recorte do 3D no núcleo
// dá os mesmos polígonos que `pyclipper` (mesmo código, mesmas opções: Clipper() sem InitOptions, use_lines).
#include <cstdint>
#include <cstdlib>
#include <vector>
#include "clipper.hpp"

using namespace ClipperLib;

namespace {

void serializar_no(const PolyNode* no, std::vector<int64_t>& s) {
    s.push_back(no->IsHole() ? 1 : 0);
    s.push_back(static_cast<int64_t>(no->Contour.size()));
    for (const IntPoint& p : no->Contour) {
        s.push_back(p.X);
        s.push_back(p.Y);
    }
    s.push_back(no->ChildCount());
    for (int i = 0; i < no->ChildCount(); ++i) serializar_no(no->Childs[i], s);
}

int64_t* copiar(const std::vector<int64_t>& s, int64_t* n) {
    *n = static_cast<int64_t>(s.size());
    int64_t* saida = static_cast<int64_t*>(std::malloc(sizeof(int64_t) * (s.size() ? s.size() : 1)));
    if (saida && !s.empty()) std::copy(s.begin(), s.end(), saida);
    return saida;
}

// 0 = feito; 1 = AddPath recusou um caminho (pyclipper: ClipperException); 2 = exceção do Clipper; 3 = Execute falhou
int adicionar(Clipper& c, const int64_t* xy, const int64_t* npts, const int32_t* tipos, int32_t ncaminhos) {
    int64_t k = 0;
    for (int32_t i = 0; i < ncaminhos; ++i) {
        Path caminho;
        caminho.reserve(static_cast<size_t>(npts[i]));
        for (int64_t j = 0; j < npts[i]; ++j, k += 2) caminho.push_back(IntPoint(xy[k], xy[k + 1]));
        if (!c.AddPath(caminho, tipos[i] == 0 ? ptSubject : ptClip, true)) return 1;
    }
    return 0;
}

}  // namespace

extern "C" {

// Execute2 (PolyTree): a árvore em pré-ordem, [filhos da raiz, (é furo, n, x0, y0, …, filhos, …)…]
int estructo_clipper_arvore(const int64_t* xy, const int64_t* npts, const int32_t* tipos, int32_t ncaminhos,
                            int32_t operacao, int32_t preench_sujeito, int32_t preench_recorte,
                            int64_t** saida, int64_t* nsaida) {
    *saida = nullptr;
    *nsaida = 0;
    try {
        Clipper c;
        int r = adicionar(c, xy, npts, tipos, ncaminhos);
        if (r) return r;
        PolyTree arvore;
        if (!c.Execute(static_cast<ClipType>(operacao), arvore, static_cast<PolyFillType>(preench_sujeito),
                       static_cast<PolyFillType>(preench_recorte)))
            return 3;
        std::vector<int64_t> s;
        s.push_back(arvore.ChildCount());
        for (int i = 0; i < arvore.ChildCount(); ++i) serializar_no(arvore.Childs[i], s);
        *saida = copiar(s, nsaida);
        return *saida ? 0 : 2;
    } catch (...) {
        return 2;
    }
}

// Execute (Paths): [n caminhos, (n pontos, x0, y0, …)…]
int estructo_clipper_caminhos(const int64_t* xy, const int64_t* npts, const int32_t* tipos, int32_t ncaminhos,
                              int32_t operacao, int32_t preench_sujeito, int32_t preench_recorte,
                              int64_t** saida, int64_t* nsaida) {
    *saida = nullptr;
    *nsaida = 0;
    try {
        Clipper c;
        int r = adicionar(c, xy, npts, tipos, ncaminhos);
        if (r) return r;
        Paths caminhos;
        if (!c.Execute(static_cast<ClipType>(operacao), caminhos, static_cast<PolyFillType>(preench_sujeito),
                       static_cast<PolyFillType>(preench_recorte)))
            return 3;
        std::vector<int64_t> s;
        s.push_back(static_cast<int64_t>(caminhos.size()));
        for (const Path& p : caminhos) {
            s.push_back(static_cast<int64_t>(p.size()));
            for (const IntPoint& q : p) {
                s.push_back(q.X);
                s.push_back(q.Y);
            }
        }
        *saida = copiar(s, nsaida);
        return *saida ? 0 : 2;
    } catch (...) {
        return 2;
    }
}

// pyclipper.Area
double estructo_clipper_area(const int64_t* xy, int64_t n) {
    Path p;
    p.reserve(static_cast<size_t>(n));
    for (int64_t j = 0; j < n; ++j) p.push_back(IntPoint(xy[2 * j], xy[2 * j + 1]));
    return Area(p);
}

void estructo_clipper_liberar(int64_t* p) { std::free(p); }

}  // extern "C"
