import csv, os
from flask import Flask, render_template, request, redirect, url_for, flash

ARQ_ESTOQUE = "estoque.csv"
ARQ_LOG = "movimentos.txt"
ARQ_DICIONARIO = "palavras_validas.txt"
LIMITE_ESTOQUE_BAIXO = 5

app = Flask(__name__)
app.secret_key = "SenhaSegura123"

#Arquivos auxiliares
def garantir_arquivos(): #Cria os arquivos .txt se não existirem
    if not os.path.exists(ARQ_LOG):
        with open(ARQ_LOG, "w", encoding="utf-8") as f:
            f.write("=== LOG DE MOVIMENTAÇÕES ===\n")
    if not os.path.exists(ARQ_DICIONARIO):
        with open(ARQ_DICIONARIO, "w", encoding="utf-8") as f:
            f.write("caneta\nlapis\ncaderno\nborracha\nregua\n"
                    "mochila\nestojo\npapel\ntinta\nmarcador\n")

def registrar_log(msg): #Acrescenta uma linha no arquivo de log
    with open(ARQ_LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")

def ler_dicionario(): #Retorna um conjunto de palavras válidas do arquivo de dicionário
    with open(ARQ_DICIONARIO, "r", encoding="utf-8") as f:
        return set(f.read().lower().split())

#CSV 
def carregar_estoque():
    produtos = []
    if not os.path.exists(ARQ_ESTOQUE):
        return produtos
    with open(ARQ_ESTOQUE, "r", encoding="utf-8", newline="") as f:
        for linha in csv.DictReader(f, delimiter=";"):
            try:
                produtos.append({
                    "codigo": linha["codigo"],
                    "nome": linha["nome"],
                    "quantidade": int(linha["quantidade"]),
                    "preco": float(linha["preco"]),
                })
            except (ValueError, KeyError) as e:
                registrar_log(f"[AVISO] linha ignorada: {e}")
    return produtos

def salvar_estoque(produtos):
    with open(ARQ_ESTOQUE, "w", encoding="utf-8", newline="") as f:
        campos = ["codigo", "nome", "quantidade", "preco"]
        w = csv.DictWriter(f, fieldnames=campos, delimiter=";")
        w.writeheader()
        for p in produtos:
            w.writerow(p)

#Regras de negócio
def nome_valido(nome, dicionario):
    if not nome or not nome.strip():
        raise ValueError("O nome não pode ser vazio.")
    palavras = nome.lower().split()
    invalidas = [p for p in palavras if p not in dicionario]
    if invalidas:
        raise ValueError(f"Palavra(s) não reconhecida(s): {', '.join(invalidas)}")

def gerar_codigo(produtos):
    if not produtos:
        return "P001"
    nums = [int(p["codigo"][1:]) for p in produtos
            if p["codigo"][:1].isupper() and p["codigo"][1:].isdigit()]
    return f"P{(max(nums) + 1 if nums else 1):03d}"

#Rotas
@app.route("/")
def index():
    produtos = carregar_estoque()
    faltando = [p for p in produtos if p["quantidade"] < LIMITE_ESTOQUE_BAIXO]
    stats = {
        "total": len(produtos),
        "maior": max((p["quantidade"] for p in produtos), default=0),
        "menor": min((p["quantidade"] for p in produtos), default=0),
        "soma": sum(p["quantidade"] for p in produtos),
    }
    return render_template("index.html", produtos=produtos,
                           faltando=faltando, stats=stats,
                           limite=LIMITE_ESTOQUE_BAIXO)

@app.route("/cadastrar", methods=["POST"])
def cadastrar():
    try:
        nome = request.form["nome"].strip()
        nome_valido(nome, ler_dicionario())
        qtd = int(request.form["quantidade"])
        preco = float(request.form["preco"].replace(",", "."))
        if qtd < 0 or preco < 0:
            raise ValueError("Quantidade e preço devem ser ≥ 0.")
        produtos = carregar_estoque()
        cod = gerar_codigo(produtos)
        produtos.append({"codigo": cod, "nome": nome,
                         "quantidade": qtd, "preco": preco})
        salvar_estoque(produtos)
        registrar_log(f"[CADASTRO] {cod} - {nome} qtd={qtd}")
        flash(f"Produto {cod} cadastrado.", "ok")
    except (ValueError, KeyError) as e:
        flash(f"Erro: {e}", "erro")
    return redirect(url_for("index"))

@app.route("/movimentar/<tipo>/<codigo>", methods=["POST"])
def movimentar(tipo, codigo):
    try:
        qtd = int(request.form["qtd"])
        if qtd <= 0:
            raise ValueError("Quantidade deve ser positiva.")
        produtos = carregar_estoque()
        alvo = next((p for p in produtos if p["codigo"] == codigo), None)
        if not alvo:
            raise ValueError("Código não encontrado.")
        if tipo == "E":
            alvo["quantidade"] += qtd
        else:
            if qtd > alvo["quantidade"]:
                raise ValueError("Saída maior que o estoque disponível.")
            alvo["quantidade"] -= qtd
        salvar_estoque(produtos)
        registrar_log(f"[{'ENTRADA' if tipo=='E' else 'SAÍDA'}] {codigo} qtd={qtd} saldo={alvo['quantidade']}")
        flash(f"Novo saldo de {codigo}: {alvo['quantidade']}", "ok")
    except ValueError as e:
        flash(f"Erro: {e}", "erro")
    return redirect(url_for("index"))

@app.route("/excluir/<codigo>", methods=["POST"])
def excluir(codigo):
    produtos = carregar_estoque()
    for i, p in enumerate(produtos):
        if p["codigo"] == codigo:
            removido = produtos.pop(i)
            salvar_estoque(produtos)
            registrar_log(f"[EXCLUSÃO] {removido['codigo']} - {removido['nome']}")
            flash(f"{removido['nome']} removido.", "ok")
            return redirect(url_for("index"))
    flash("Código não encontrado.", "erro")
    return redirect(url_for("index"))

if __name__ == "__main__":
    garantir_arquivos()
    app.run(debug=True)