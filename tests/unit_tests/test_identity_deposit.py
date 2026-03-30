"""Unit tests for identity deposit display feature (issue #344)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from bittensor_cli.src.bittensor.balances import Balance
from bittensor_cli.src.bittensor.subtensor_interface import SubtensorInterface

SS58 = "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY"
SUBNETS = "bittensor_cli.src.commands.subnets.subnets"
IDENTITY = {
    k: ""
    for k in [
        "subnet_name",
        "github_repo",
        "subnet_contact",
        "subnet_url",
        "discord",
        "description",
        "logo_url",
        "additional",
    ]
}


def _subtensor_mock():
    s = MagicMock()
    s.substrate = MagicMock()
    s.substrate.compose_call = AsyncMock()
    return s


def _wallet_mock():
    w = MagicMock()
    w.coldkeypub.ss58_address = SS58
    return w


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method,constant,rao",
    [
        ("get_identity_deposit", "IdentityDeposit", 100_000_000),
        ("get_subnet_identity_deposit", "SubnetIdentityDeposit", 500_000_000),
    ],
)
async def test_deposit_methods_return_balance_or_none(method, constant, rao):
    sub = SubtensorInterface("finney")
    sub.substrate = MagicMock()
    sub.substrate.get_constant = AsyncMock(return_value=MagicMock(value=rao))
    assert await getattr(sub, method)() == Balance.from_rao(rao)
    sub.substrate.get_constant = AsyncMock(return_value=None)
    assert await getattr(sub, method)() is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "deposit_val,expected",
    [
        (Balance.from_tao(0.5), "0.5"),
        (None, "deposit fee"),
    ],
)
async def test_set_identity_prompt_shows_deposit_or_fallback(deposit_val, expected):
    from bittensor_cli.src.commands.subnets.subnets import set_identity

    s = _subtensor_mock()
    s.subnet_exists = AsyncMock(return_value=True)
    s.get_balance = AsyncMock(return_value=Balance.from_tao(10.0))
    s.get_subnet_identity_deposit = AsyncMock(return_value=deposit_val)
    with (
        patch(f"{SUBNETS}.unlock_key", return_value=MagicMock(success=True)),
        patch(f"{SUBNETS}.confirm_action", return_value=False) as mock_confirm,
    ):
        await set_identity(
            wallet=_wallet_mock(),
            subtensor=s,
            netuid=1,
            subnet_identity={**IDENTITY, "subnet_name": "T"},
            prompt=True,
        )
        assert expected in mock_confirm.call_args[0][0].lower()


@pytest.mark.asyncio
async def test_set_identity_rejects_insufficient_balance():
    from bittensor_cli.src.commands.subnets.subnets import set_identity

    s = _subtensor_mock()
    s.subnet_exists = AsyncMock(return_value=True)
    s.get_subnet_identity_deposit = AsyncMock(return_value=Balance.from_tao(5.0))
    s.get_balance = AsyncMock(return_value=Balance.from_tao(1.0))
    with (
        patch(f"{SUBNETS}.unlock_key", return_value=MagicMock(success=True)),
        patch(f"{SUBNETS}.print_error") as mock_err,
    ):
        result, _ = await set_identity(
            wallet=_wallet_mock(),
            subtensor=s,
            netuid=1,
            subnet_identity={**IDENTITY, "subnet_name": "T"},
            prompt=False,
        )
        assert result is False
        assert "not enough" in mock_err.call_args[0][0].lower()


@pytest.mark.asyncio
async def test_register_rejects_when_burn_plus_deposit_exceeds_balance():
    from bittensor_cli.src.commands.subnets.subnets import register_subnetwork_extrinsic

    s = _subtensor_mock()
    s.get_balance = AsyncMock(return_value=Balance.from_tao(2.0))
    s.get_subnet_identity_deposit = AsyncMock(return_value=Balance.from_tao(1.0))
    with (
        patch(
            f"{SUBNETS}.burn_cost",
            new_callable=AsyncMock,
            return_value=Balance.from_tao(1.5),
        ),
        patch(f"{SUBNETS}.print_error") as mock_err,
        patch(f"{SUBNETS}.confirm_action", return_value=True),
        patch(f"{SUBNETS}.console"),
    ):
        success, _, _ = await register_subnetwork_extrinsic(
            subtensor=s,
            wallet=_wallet_mock(),
            subnet_identity={**IDENTITY, "subnet_name": "T"},
            proxy=None,
            prompt=True,
        )
        assert success is False
        assert "not enough" in mock_err.call_args[0][0].lower()
