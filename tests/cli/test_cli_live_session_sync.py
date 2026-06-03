from unittest.mock import MagicMock, patch

from cli import HermesCLI


def _make_cli():
    cli_obj = HermesCLI.__new__(HermesCLI)
    cli_obj.session_id = "sess_live"
    cli_obj.conversation_history = [
        {"role": "user", "content": "from terminal"},
        {"role": "assistant", "content": "terminal reply"},
    ]
    cli_obj._session_db = MagicMock()
    cli_obj._agent_running = False
    cli_obj.agent = MagicMock()
    return cli_obj


class TestCliLiveSessionSync:
    def test_imports_messages_appended_by_another_gateway_process(self):
        cli_obj = _make_cli()
        restored = cli_obj.conversation_history + [
            {"role": "user", "content": "from discord"},
            {"role": "assistant", "content": "discord reply"},
        ]
        cli_obj._session_db.get_messages_as_conversation.return_value = restored

        with patch("cli._cprint") as mock_cprint:
            imported = cli_obj._sync_external_session_messages()

        assert imported == 2
        assert cli_obj.conversation_history == restored
        assert cli_obj.agent._session_messages == restored
        assert cli_obj.agent._last_flushed_db_idx == len(restored)
        printed = " ".join(str(call) for call in mock_cprint.call_args_list)
        assert "synced 2 new messages" in printed
        assert "from Discord" in printed or "from discord" in printed

    def test_displays_but_does_not_import_while_agent_is_running(self):
        cli_obj = _make_cli()
        cli_obj._agent_running = True
        cli_obj._session_db.get_messages_as_conversation.return_value = cli_obj.conversation_history + [
            {"role": "user", "content": "late"},
        ]

        with patch("cli._cprint") as mock_cprint:
            imported = cli_obj._sync_external_session_messages()

        assert imported == 0
        assert len(cli_obj.conversation_history) == 2
        printed = " ".join(str(call) for call in mock_cprint.call_args_list)
        assert "synced 1 new message" in printed
        assert "late" in printed

    def test_running_turn_notice_is_not_duplicated_on_repeated_polls(self):
        cli_obj = _make_cli()
        cli_obj._agent_running = True
        cli_obj._session_db.get_messages_as_conversation.return_value = cli_obj.conversation_history + [
            {"role": "user", "content": "late"},
        ]

        with patch("cli._cprint") as mock_cprint:
            cli_obj._sync_external_session_messages()
            cli_obj._sync_external_session_messages()

        printed = " ".join(str(call) for call in mock_cprint.call_args_list)
        assert printed.count("synced 1 new message") == 1

    def test_replaces_history_when_external_rewrite_changes_same_length_transcript(self):
        cli_obj = _make_cli()
        rewritten = [
            {"role": "user", "content": "edited from gateway"},
            {"role": "assistant", "content": "new reply"},
        ]
        cli_obj._session_db.get_messages_as_conversation.return_value = rewritten

        with patch("cli._cprint") as mock_cprint:
            imported = cli_obj._sync_external_session_messages()

        assert imported == 0
        assert cli_obj.conversation_history == rewritten
        printed = " ".join(str(call) for call in mock_cprint.call_args_list)
        assert "reloaded session transcript" in printed
