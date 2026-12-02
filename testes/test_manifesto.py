"""Regras do manifesto.json da release (só biblioteca padrão)."""
import getpass
import json
import os
import re
import subprocess
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MANIFESTO = RAIZ / "manifesto.json"

CAMPOS = ("nome", "arquivo", "versao", "origem", "licenca", "arquivo_licenca", "sha256", "bytes",
          "bytes_gzip", "comando", "entrada", "saida", "nota", "usado_por")
LICENCAS = {"MIT", "Apache-2.0", "BSD-3-Clause", "OFL-1.1"}
# Os 11 blocos da v1.0.0, com o sha256 e o tamanho publicados: uma versão publicada nunca muda.
BLOCOS_V1_0_0 = {
    "ort-js": ("0730816731ce2cdfb06f273da065d4a1c7091eb9d1756a83b2916c8a89d015e2", 117732),
    "ort-wasm": ("39f9f0894d478800487ed9f7dbe92618498db320cf55c8e3d89adff8dce658da", 26781914),
    "modelo-fundo": ("e84fc0ea8363cd09859149cd9af9117dce3f8d8e21cff2bc7502d1d23c3ea2a9", 65713142),
    "modelo-apagar": ("6f1f3530a1a2324b19752018ce756088b07973cda8d7d890034ace5c8a48c40b", 28079181),
    "modelo-melhorar": ("19ddb5fbc6ef878d7d5ebb1e353af3027b69ac3e6f75d004afecb0c0b1387147", 4866418),
    "sqljs-js": ("35e39a73b2e0bc1c2202a4cadb23bcf7a3a77071a39c270f014402968785b95f", 45129),
    "sqljs-wasm": ("38c14f6e379210bc942bdc4ebca44e7bfdb4318ecc1c72ca666a28fdce96670a", 658410),
    "duckdb-js": ("4a2a65f0fd73dab71b6b3696eb5044ba1a5162f0489e50cd510414d75d8c7e90", 1364364),
    "duckdb-wasm": ("4c221bfa59c11f24dbd750e70c90b9252eca6eec5633936e6a2ec766e55fd879", 34242586),
    "fonte-poppins-regular": ("b0653084f9cb32182937a1419b2666839234a54fb0604632b160aa3002153bde", 8068),
    "fonte-poppins-semibold": ("9ad5979a1f2cd7f90e04a16e35ec05a919b70867b60fa9907f45586bb69f589c", 8156),
}
NOMES = set(BLOCOS_V1_0_0) | {"sheetjs-js"}
URL_BASE = "https://github.com/mbsbrands/omnitech-dependencies/releases/download/v1.1.0/"
SHEETJS_URL = "https://cdn.sheetjs.com/xlsx-0.20.3/xlsx-0.20.3.tgz"
SHEETJS_SHA256 = "0cb353f830d7288385492c83d277b058ddeac664ca51cf1393aa1fd3e2b70939"


def nomes_proibidos() -> set[str]:
    """Nomes de quem roda os testes, lidos da máquina e do git (nunca escritos no repositório)."""
    nomes = set()
    try:
        nomes.add(getpass.getuser())
    except Exception:
        pass
    for chave in ("user.name", "user.email"):
        try:
            valor = subprocess.run(["git", "config", chave], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
        except OSError:
            valor = ""
        if valor:
            nomes.add(valor)
            nomes.add(valor.split("@")[0])
            nomes.update(p for p in re.split(r"[\s.@_-]+", valor.split("@")[0]) if len(p) >= 4)
    nomes.add(os.path.expanduser("~"))
    return {n for n in nomes if n and len(n) >= 4}


class TestManifesto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = MANIFESTO.read_text(encoding="utf-8")
        cls.m = json.loads(cls.texto)

    def test_campos_completos(self):
        """Todo bloco tem todos os campos, com sha256 de 64 hexadecimais e tamanhos inteiros positivos."""
        for b in self.m["blocos"]:
            with self.subTest(bloco=b.get("nome")):
                self.assertEqual(set(CAMPOS) - set(b), set(), "campos que faltam")
                self.assertRegex(b["sha256"], r"^[0-9a-f]{64}$")
                for k in ("bytes", "bytes_gzip"):
                    self.assertIsInstance(b[k], int)
                    self.assertGreater(b[k], 0)
                self.assertIsInstance(b["entrada"], dict)
                self.assertIsInstance(b["saida"], dict)
                self.assertTrue(b["usado_por"])
                self.assertLessEqual(set(b["usado_por"]), {"imagem", "dados"})
                for k in ("nome", "arquivo", "versao", "origem", "comando", "nota"):
                    self.assertTrue(isinstance(b[k], str) and b[k].strip(), k)

    def test_licenca_conhecida_com_arquivo(self):
        """A licença é uma de MIT, Apache-2.0, BSD-3-Clause ou OFL-1.1, e o arquivo dela existe em LICENSES/."""
        for b in self.m["blocos"]:
            with self.subTest(bloco=b["nome"]):
                self.assertIn(b["licenca"], LICENCAS)
                self.assertTrue(b["arquivo_licenca"].startswith("LICENSES/"))
                self.assertTrue((RAIZ / b["arquivo_licenca"]).is_file(), b["arquivo_licenca"])

    def test_licencas_embutidas_com_arquivo(self):
        """Cada licença embutida num bloco (licencas_embutidas) tem o seu arquivo em LICENSES/; o duckdb-js declara Apache-2.0 e 0BSD."""
        por_nome = {b["nome"]: b for b in self.m["blocos"]}
        self.assertEqual(por_nome["duckdb-js"].get("licencas_embutidas"), ["Apache-2.0", "0BSD"])
        for b in self.m["blocos"]:
            for licenca in b.get("licencas_embutidas", []):
                with self.subTest(bloco=b["nome"], licenca=licenca):
                    self.assertTrue((RAIZ / "LICENSES" / f"{licenca}.txt").is_file())

    def test_nomes_e_arquivos_sem_repeticao(self):
        """Os nomes de bloco não se repetem, são os 12 combinados, e cada um tem arquivo próprio."""
        nomes = [b["nome"] for b in self.m["blocos"]]
        self.assertEqual(len(nomes), len(set(nomes)))
        self.assertEqual(set(nomes), NOMES)
        arquivos = [b["arquivo"] for b in self.m["blocos"]]
        self.assertEqual(len(arquivos), len(set(arquivos)))
        for a in arquivos:
            self.assertNotIn("/", a)
            self.assertNotEqual(a, "manifesto.json")

    def test_url_base_com_a_versao(self):
        """A url_base termina em /v<versao>/ e aponta para as releases deste repositório."""
        self.assertRegex(self.m["versao"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(self.m["url_base"].endswith(f"/v{self.m['versao']}/"))
        self.assertEqual(self.m["url_base"], URL_BASE)

    def test_blocos_da_v1_0_0_sem_mudanca(self):
        """Os 11 blocos da v1.0.0 continuam com o mesmo sha256 e o mesmo tamanho, na mesma ordem, e o novo vem no fim."""
        nomes = [b["nome"] for b in self.m["blocos"]]
        self.assertEqual(nomes, list(BLOCOS_V1_0_0) + ["sheetjs-js"])
        for b in self.m["blocos"][:len(BLOCOS_V1_0_0)]:
            with self.subTest(bloco=b["nome"]):
                self.assertEqual((b["sha256"], b["bytes"]), BLOCOS_V1_0_0[b["nome"]])

    def test_sheetjs(self):
        """O bloco sheetjs-js é o xlsx.mini.min.js do SheetJS 0.20.3, do tarball oficial, Apache-2.0, para a skill de dados."""
        b = {x["nome"]: x for x in self.m["blocos"]}["sheetjs-js"]
        self.assertEqual(b["arquivo"], "xlsx.mini.min.js")
        self.assertIn("0.20.3", b["versao"])
        self.assertIn(SHEETJS_URL, b["origem"])
        self.assertIn("package/dist/xlsx.mini.min.js", b["origem"])
        self.assertEqual(b["licenca"], "Apache-2.0")
        self.assertEqual(b["arquivo_licenca"], "LICENSES/Apache-2.0.txt")
        self.assertEqual(b["sha256"], SHEETJS_SHA256)
        self.assertEqual(b["bytes"], 279523)
        self.assertEqual(b["bytes_gzip"], 86055)
        self.assertEqual(b["usado_por"], ["dados"])
        self.assertIn("rede", b["nota"])
        self.assertIn("SheetJS", (RAIZ / "LICENSES" / "Apache-2.0.txt").read_text(encoding="utf-8"))

    def test_sem_nome_de_pessoa_nem_caminho_local(self):
        """O manifesto não contém nome de pessoa (de quem roda, lido do git e da máquina) nem caminho local."""
        for proibido in ("/" + "Users" + "/", "/home/", "C:\\", "~/"):
            self.assertNotIn(proibido, self.texto)
        baixo = self.texto.lower()
        for nome in nomes_proibidos():
            self.assertNotIn(nome.lower(), baixo)


class TestRepositorio(unittest.TestCase):
    def test_nenhum_arquivo_com_caminho_local(self):
        """Nenhum arquivo do repositório (fora de dist/ e .git/) traz caminho local de máquina (a pasta de usuários do macOS)."""
        marca = "/" + "Users" + "/"
        for p in RAIZ.rglob("*"):
            partes = p.relative_to(RAIZ).parts
            if not p.is_file() or partes[0] in (".git", "dist") or "__pycache__" in partes:
                continue
            with self.subTest(arquivo=str(p.relative_to(RAIZ))):
                self.assertNotIn(marca, p.read_text(encoding="utf-8", errors="replace"))

    def test_nenhum_arquivo_com_nome_de_quem_roda(self):
        """Fora de LICENSES/ (avisos de copyright de terceiros), nenhum arquivo traz o nome de quem roda."""
        nomes = [n.lower() for n in nomes_proibidos()]
        for p in RAIZ.rglob("*"):
            partes = p.relative_to(RAIZ).parts
            if not p.is_file() or partes[0] in (".git", "dist", "LICENSES") or "__pycache__" in partes:
                continue
            texto = p.read_text(encoding="utf-8", errors="replace").lower()
            for nome in nomes:
                with self.subTest(arquivo=str(p.relative_to(RAIZ))):
                    self.assertNotIn(nome, texto)


if __name__ == "__main__":
    unittest.main()
