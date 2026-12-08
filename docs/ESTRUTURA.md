# Estrutura do repositório

```
ingetrazo-hidraulica/
├── README.md                  página inicial do GitHub
├── LICENSE.md                 GPL-3.0-or-later
├── CONTRIBUTING.md            como contribuir
├── SECURITY.md                o que o plugin acessa
├── .gitignore
│
├── src/
│   ├── hidraulica.py          A EXTENSÃO (arquivo único)
│   └── ListaMateriais.html    página de orçamento
│
├── data/
│   └── dimensoes_tigre.json   cotas de catálogo (gerado do Python)
│
├── docs/
│   ├── MANUAL.md              manual de utilização
│   ├── GEOMETRIA.md           como a geometria foi construída
│   ├── ORCAMENTO.md           fluxo da lista de materiais
│   ├── NORMAS.md              referências normativas
│   ├── DESENVOLVIMENTO.md     decisões e armadilhas
│   └── CHANGELOG.md           histórico de versões
│
├── examples/
│   └── README.md              como experimentar
│
├── tests/
│   └── test_puro.py           testes do miolo (sem o IngeTrazo)
│
└── .github/workflows/
    └── testes.yml             CI: roda os testes a cada push
```

## O que NÃO vai para o repositório

Ver `.gitignore`:

- documentos `.igz` (binários, dados de projeto do cliente);
- saídas geradas (`.json`, `.csv`, `.pdf` da pasta de trabalho);
- `restauracao/` (pontos de restauração locais);
- `.dsh/` (ambiente do agente de IA).

## Como atualizar o repositório

A pasta de trabalho é a fonte. Depois de uma mudança aprovada:

```powershell
# na pasta de trabalho, não no repo
Copy-Item hidraulica_ext\hidraulica.py          repo-ithub\src\hidraulica.py
Copy-Item ListaMateriais.html                   repo-ithub\src\ListaMateriais.html
Copy-Item data\dimensoes_tigre.json             repo-ithub\data\dimensoes_tigre.json
Copy-Item tests\test_puro.py                    repo-ithub\tests\test_puro.py
Copy-Item docs\MANUAL.md                        repo-ithub\docs\MANUAL.md
Copy-Item docs\ORCAMENTO-README.md              repo-ithub\docs\ORCAMENTO.md

# conferir a versão antes de commitar
Select-String repo-ithub\src\hidraulica.py -Pattern '^VERSAO'

# rodar os testes
python repo-ithub\tests\test_puro.py
```
