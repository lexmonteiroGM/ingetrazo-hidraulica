# Contribuindo

Obrigado pelo interesse! Este projeto nasceu de uso profissional real em
projeto hidráulico, e toda correção técnica é bem-vinda.

## Antes de abrir uma issue

Verifique se o problema está descrito em **docs/MANUAL.md → Problemas comuns**
ou em **docs/DESENVOLVIMENTO.md → Armadilhas**.

Uma boa issue traz:

- versão (aparece no título do painel: «Tubulação hidráulica · v3.4»);
- o que você esperava e o que aconteceu;
- os **nós do eixo** do trecho problemático (valores em metros), se possível;
- captura de tela.

## Antes de enviar uma peça nova

Leia **docs/GEOMETRIA.md → «Peça nova: as sete etapas»**. Peça que não passa
pelas sete aparece no desenho mas não no orçamento (ou vice-versa).

Resumo:

| # | Etapa |
|---|---|
| 1 | Cotas do fabricante |
| 2 | Item no `CATALOGO` |
| 3 | Nome e norma |
| 4 | Geometria |
| 5 | Detecção (se nasce do desenho) |
| 6 | **Orçamento** (lista, PDF, HTML) |
| 7 | Teste |

A etapa 6 é a que mais se esquece.

## Testes

```bash
python tests/test_puro.py
```

Roda sem o IngeTrazo (usa stubs de PySide6). Todo pull request deve manter
a suíte verde.

## Estilo

- código em **português** para nomes de domínio (peça, joelho, ramal, eixo);
- comentário explica **por que**, não o que;
- nada de `except: pass` silencioso — já escondeu três bugs reais;
- cotas sempre com **fonte** e **unidade**.

## Licença dos commits

Ao contribuir você concorda que a contribuição é licenciada sob
**GPL-3.0-or-later**, a mesma do projeto.
