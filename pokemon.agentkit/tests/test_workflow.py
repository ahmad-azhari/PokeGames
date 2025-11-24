import os
import sys
import pathlib
import pytest


@pytest.mark.skipif(not os.getenv("OPENAI_API_KEY"), reason="Requires OPENAI_API_KEY to run end-to-end")
def test_orchestrator_minimal_run():
	# Make `src/` importable
	repo_root = pathlib.Path(__file__).resolve().parents[1]
	src_path = str(repo_root / "src")
	if src_path not in sys.path:
		sys.path.insert(0, src_path)

	from orchestrator import Orchestrator

	# Ensure vector store exists; if not, try to build quickly
	persist_dir = os.path.join("data", "chroma")
	if not os.path.exists(persist_dir) or not os.listdir(persist_dir):
		try:
			from ingest import build_vectorstore
			build_vectorstore()
		except Exception as e:
			pytest.skip(f"Skipping: cannot build vector store ({e})")

	orch = Orchestrator()
	res = orch.run(topic="¿Qué ventajas tiene Bulbasaur sobre Charmander?", style="claro", goals="listar ventajas con fuentes")

	assert isinstance(res.final_draft, str) and len(res.final_draft) > 0
	assert isinstance(res.sources, list)

