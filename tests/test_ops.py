import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import aiosqlite

os.environ["TELEGRAM_TOKEN"] = "123456789:TEST_TOKEN_USED_ONLY_FOR_LOCAL_UNIT_TESTS"
os.environ["TELEGRAM_ADMIN_IDS"] = "111"
os.environ["HOUSING_MODE"] = "pilot"
os.environ.pop("MOLLIE_API_KEY", None)
import main
from ops_monitor import OpsMonitor, parse_admin_ids, utc_now


def message(user, chat_type="private"):
    return SimpleNamespace(
        from_user=SimpleNamespace(id=user),
        chat=SimpleNamespace(type=chat_type),
        answer=AsyncMock(),
    )


class OpsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(main, "DB_PATH", str(Path(self.temp.name) / "bot.db")).start()
        patch.object(main, "ops", OpsMonitor()).start()
        await main.init_db()

    async def test_admin_is_private_and_read_only(self):
        for msg in (message(222), message(111, "group")):
            await main.cmd_admin(msg)
            msg.answer.assert_not_awaited()
        await main.add_user(111)
        before = await main.get_user(111)
        msg = message(111)
        await main.cmd_admin(msg)
        self.assertIn("Пользователей: 1", msg.answer.await_args.args[0])
        self.assertEqual(await main.get_user(111), before)

    async def test_pilot_rejects_non_admin(self):
        handler = AsyncMock()
        denied = message(222)
        await main.pilot_access(handler, denied, {})
        handler.assert_not_awaited()
        denied.answer.assert_awaited_once()
        await main.pilot_access(handler, message(111), {})
        handler.assert_awaited_once()

    async def test_ops_test_only_goes_to_invoking_admin(self):
        denied = message(222)
        with redirect_stdout(StringIO()) as log:
            await main.cmd_admin_test(denied)
            denied.answer.assert_not_awaited()
            allowed = message(111)
            await main.cmd_admin_test(allowed)
            allowed.answer.assert_awaited_once()
        self.assertIn("housing_ops admin_test_delivered", log.getvalue())
        self.assertNotIn("111", log.getvalue())
        self.assertIsNone(main.ops.last_delivery)

    async def test_health_is_coarse_and_fails_closed(self):
        self.assertEqual((await main.health(None)).status, 503)
        main.ops.started = utc_now()
        main.ops.telegram_ok = True
        healthy = await main.health(None)
        self.assertEqual(healthy.status, 200)
        self.assertEqual(healthy.text, "OK")
        main.ops.telegram_ok = False
        self.assertEqual((await main.health(None)).status, 503)

    async def test_mollie_paid_and_redelivered_only_activates_once(self):
        await main.add_user(111)
        async with aiosqlite.connect(main.DB_PATH) as db:
            await db.execute("INSERT INTO payments VALUES ('tr_fixture',111,'Premium',4)")
            await db.execute("INSERT INTO payment_quotes VALUES ('tr_fixture','9.99')")
            await db.commit()
        payment = SimpleNamespace(is_paid=lambda: True, amount={"currency":"EUR","value":"9.99"})
        request = SimpleNamespace(post=AsyncMock(return_value={"id":"tr_fixture"}))
        telegram = SimpleNamespace(send_message=AsyncMock())
        with patch.object(main,"MOLLIE_API_KEY","test_fixture"), patch.object(main.mollie.payments.__class__,"get",return_value=payment), patch.object(main,"bot",telegram):
            self.assertEqual((await main.mollie_webhook(request)).status, 200)
            first = await main.get_user(111)
            self.assertEqual(first[6], "Premium")
            self.assertEqual((await main.mollie_webhook(request)).status, 200)
            self.assertEqual(await main.get_user(111), first)
            telegram.send_message.assert_awaited_once()

    async def test_fixture_housing_delivery_deduplicates_and_is_private(self):
        for user in (111, 222):
            await main.add_user(user)
        async with aiosqlite.connect(main.DB_PATH) as db:
            await db.execute("UPDATE users SET city='Eindhoven', max_price=1500, plan='Premium', subscription_end='2099-01-10 18:00:00', night_mode=0")
            await db.commit()
        async def parser(city, radius, counters):
            counters["source_ok"] += 1
            return [("Apartment €1200", "https://housing.example.test/1")]
        telegram = SimpleNamespace(send_message=AsyncMock())
        with patch.multiple(main, parse_pararius=parser,parse_kamernet=parser,parse_huurwoningen=parser,parse_funda=parser,bot=telegram), patch("main.asyncio.sleep", new=AsyncMock()):
            counts = main.ops.begin()
            await main.parse_and_send(counts)
            self.assertEqual(counts["sent"],1)
            self.assertEqual(counts["source_ok"],4)
            self.assertEqual(counts["listings"],1)
            telegram.send_message.assert_awaited_once()
            self.assertEqual(telegram.send_message.await_args.args[0],111)
            await main.parse_and_send(main.ops.begin())
            telegram.send_message.assert_awaited_once()

    def test_validate_ids(self):
        self.assertEqual(parse_admin_ids("111, 222,111"),{111,222})
        for raw in ("foo", "0", "1.1", "๑๑"):
            with self.assertRaises(ValueError):
                parse_admin_ids(raw)


if __name__ == "__main__":
    unittest.main()
