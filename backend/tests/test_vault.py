from app.core.vault import ArtifactVault


def test_vault_stores_and_verifies(tmp_path):
    vault = ArtifactVault(tmp_path)
    artifact = vault.store("brief.md", "# UNX2", "test")
    result = vault.verify(artifact["id"])
    assert result["valid"] is True


def test_vault_detects_tampering(tmp_path):
    vault = ArtifactVault(tmp_path)
    artifact = vault.store("brief.md", "original", "test")
    content_path = tmp_path / artifact["content_file"]
    content_path.write_text("tampered", encoding="utf-8")
    result = vault.verify(artifact["id"])
    assert result["valid"] is False
