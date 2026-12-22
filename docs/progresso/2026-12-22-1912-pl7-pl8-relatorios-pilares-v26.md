## 22/12/2026 — PL.7 e PL.8: relatórios de pilares contra o TQS V26

- **O que mudou:** CARPIL com a tabela das vigas de transição; LISPIL do pilar-parede com a chamada dos efeitos
  localizados, e cada bitola agora só aparece se as faixas da 15.9.3 passam (antes a nota dizia «passa» sem essa
  verificação); SELEC com o nome da seção qualquer, «ELZD» e «S*». Páginas Pilares, Pilar e Lance no layout da V26, com o
  desenho da seção, e página nova para cada combinação. Nenhum dimensionamento mudou.
- **Conferência:** obra-padrão importada e processada (`tools/bench/capturar_pl8.py`, 2,5 min com o núcleo em Rust):
  formas das linhas iguais às do TQS; P16 na V5 com 33,78 tf (TQS: 34,26).
- **Oráculos:** corpo livre da viga de transição (73 kN), faixas do pilar 100 × 19, 25 % da 18.5 à mão, 11.3.3.4.3 à mão.
- **Testes trocados de propósito (layout, não cálculo):** no PL.1, ν passa de «0.05» a «0.054» e λ da lista vai do menor
  ao maior das duas direções, como na V26.
- **Cores (Eng. Rodrigo, 22/12):** layout do TQS, quadros, títulos e ligações nas cores do tema do Estructo; as barras de ρ, ν e
  Sd/Rd e o desenho da seção ficam com as cores do TQS.
- **Tema escuro (Eng. Rodrigo, 22/12):** as páginas de todos os relatórios ficam claras também no tema escuro (antes o fundo
  escurecia e o texto sumia); só a moldura da janela segue o tema.
- **Pendências:** PL.9 (capturas do TQS); D-2570 a D-2572.
