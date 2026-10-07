/**
 * Configrator — منطق صفحه ابزار (تکنسین).
 * جریان: تست اتصال → شناسایی → انتخاب پروفایل → prepare → flash → polling → verify.
 * همه درخواست‌ها به REST همین سایت می‌روند؛ کل عملیات آفلاین (روی شبکه محلی) کار می‌کند.
 */
(function () {
	'use strict';

	var state = { host: '', info: null, modelId: 0, profiles: [], wifi: null };
	var fakeTimer = null;

	function $(id) { return document.getElementById(id); }

	function el(name, cls, text) {
		var e = document.createElement(name);
		if (cls) e.className = cls;
		if (text) e.textContent = text;
		return e;
	}

	async function api(path, body, method) {
		var opts = {
			method: method || 'POST',
			headers: { 'X-WP-Nonce': ConfigratorCfg.nonce, 'Content-Type': 'application/json' },
			credentials: 'same-origin'
		};
		if (body) opts.body = JSON.stringify(body || {});
		var res = await fetch(ConfigratorCfg.rest + path, opts);
		var json = await res.json();
		if (json && json.code && !json.ok) {
			throw new Error(json.message || ConfigratorCfg.i18n.failed);
		}
		return json;
	}

	function setStep(name, status) {
		var li = document.querySelector('#cfg-progress .cfg-steps li[data-step="' + name + '"]');
		if (!li) return;
		li.classList.remove('active', 'done', 'fail');
		li.classList.add(status);
	}

	function setProgress(pct) {
		var bar = $('cfg-progress-bar');
		if (bar) bar.style.width = Math.max(0, Math.min(100, pct)) + '%';
	}

	function progressFake(startPct, stepMs) {
		stopFake();
		var pct = startPct || 5;
		setProgress(pct);
		fakeTimer = setInterval(function () {
			pct = Math.min(90, pct + 2);
			setProgress(pct);
		}, stepMs || 900);
	}
	function stopFake(finalPct) {
		if (fakeTimer) { clearInterval(fakeTimer); fakeTimer = null; }
		if (finalPct !== undefined) setProgress(finalPct);
	}

	function logLine(text) {
		var box = $('cfg-progress-log');
		box.appendChild(el('div', null, text));
		box.scrollTop = box.scrollHeight;
	}

	function detectCard(info) {
		var I = ConfigratorCfg.i18n || {};
		var card = el('div', 'cfg-card');
		card.appendChild(el('strong', null, (I.detected_card || 'Modem detected') + ': ' + info.model));
		var rows = [
			[I.hw_version || 'HW', info.hw],
			[I.sw_version || 'SW', info.sw],
			[I.wifi_row || 'WiFi', null === info.wifi ? (I.wifi_check_later || '') : (info.wifi ? (I.wifi_has || 'yes') : (I.wifi_not || 'no'))]
		];
		rows.forEach(function (r) {
			var p = el('div', 'cfg-kv');
			p.appendChild(el('span', 'cfg-k', r[0] + ': '));
			p.appendChild(el('span', 'cfg-v', r[1] || '—'));
			card.appendChild(p);
		});
		return card;
	}

	function wifiCard(wifi) {
		var I = ConfigratorCfg.i18n || {};
		var card = el('div', 'cfg-card cfg-wifi');
		card.appendChild(el('strong', null, ConfigratorCfg.i18n.wifiApplied));
		wifi.forEach(function (b, i) {
			var p = el('div', 'cfg-kv');
			p.appendChild(el('span', 'cfg-k', (I.band || 'Band') + ' ' + (i + 1) + ' — '));
			p.appendChild(el('span', 'cfg-v', 'SSID: ' + b.ssid + ' | رمز: ' + b.pass));
			card.appendChild(p);
		});
		return card;
	}

	/* --- تست اتصال (جایگزین امن ping) --- */
	async function runPing() {
		var box = $('cfg-ping-result');
		box.classList.remove('cfg-hidden', 'cfg-ping-ok', 'cfg-ping-fail');
		box.textContent = 'در حال تست اتصال به ' + $('cfg-host').value.trim() + ' ...';
		try {
			var res = await api('/ping', { host: $('cfg-host').value.trim() });
			box.textContent = res.message;
			box.classList.add(res.reachable ? 'cfg-ping-ok' : 'cfg-ping-fail');
		} catch (e) {
			box.textContent = 'تست ناموفق: ' + e.message;
			box.classList.add('cfg-ping-fail');
		}
	}

	/* --- انتخاب پروفایل بر اساس مدل (مدیرکل: انتخاب دستی مدل ممکن است) --- */
	var toolmetaModels = [];

	async function loadToolmeta() {
		if (!ConfigratorCfg.isAdmin) return;
		try {
			var res = await api('/toolmeta', null, 'GET');
			toolmetaModels = res.models || [];
			var row = $('cfg-model-row');
			var sel = $('cfg-model-manual');
			row.style.display = 'flex';
			sel.innerHTML = '';
			var auto = el('option', null, 'شناسایی خودکار (توصیه‌شده)');
			auto.value = '0';
			sel.appendChild(auto);
			toolmetaModels.forEach(function (m) {
				var op = el('option', null, m.display_name);
				op.value = m.id;
				sel.appendChild(op);
			});
			sel.addEventListener('change', function () {
				var mid = Number(sel.value || 0);
				if (!mid) { showProfiles(state.modelId, state.detectedProfiles || []); return; }
				var m = toolmetaModels.find(function (x) { return Number(x.id) === mid; });
				showProfiles(mid, m ? m.profiles : []);
			});
		} catch (e) { /* مدیر نیست یا خطا — بدون انتخاب دستی ادامه می‌دهیم */ }
	}

	function showProfiles(modelId, profiles, userProfiles) {
		state.modelId = modelId || 0;
		state.detectedProfiles = profiles || [];
		var row = $('cfg-profile-row');
		var sel = $('cfg-profile');
		sel.innerHTML = '';
		// اگر مدیر مدل را دستی انتخاب کرده، پروفایل‌های همان مدل نمایش داده شود.
		var manual = ConfigratorCfg.isAdmin ? Number(($('cfg-model-manual') || {}).value || 0) : 0;
		var list = manual ? (toolmetaModels.find(function (m) { return Number(m.id) === manual; }) || { profiles: [] }).profiles : (profiles || []);
		var mine = userProfiles || [];
		if ((!manual && !state.modelId && !mine.length) || (!list.length && !mine.length)) {
			row.style.display = 'none';
			return;
		}
		row.style.display = 'flex';
		sel.appendChild(el('option', null, '—')).value = '0';
		if (list.length) {
			var g1 = document.createElement('optgroup');
			g1.label = ConfigratorCfg.i18n.global_profiles || 'Global profiles';
			list.forEach(function (p) {
				var op = el('option', null, p.name + (p.is_default ? ' ★' : ''));
				op.value = p.id;
				g1.appendChild(op);
			});
			sel.appendChild(g1);
		}
		if (mine.length) {
			var g2 = document.createElement('optgroup');
			g2.label = ConfigratorCfg.i18n.user_profiles || 'My profiles';
			mine.forEach(function (p) {
				var op = el('option', null, p.name + (p.is_default ? ' ★' : ''));
				op.value = p.id;
				g2.appendChild(op);
			});
			sel.appendChild(g2);
		}
		// پیش‌فرض: اول پروفایل پیش‌فرض اختصاصی کاربر، بعد پروفایل پیش‌فرض مدل.
		var def = mine.find(function (p) { return p.is_default; }) || list.find(function (p) { return p.is_default; });
		if (def) sel.value = String(def.id);
	}

	async function pollDetect(timeoutSec) {
		var deadline = Date.now() + timeoutSec * 1000;
		var waited = 0;
		while (Date.now() < deadline) {
			await new Promise(function (r) { setTimeout(r, 6000); });
			waited += 6;
			setProgress(Math.min(90, 62 + waited * 0.7));
			try {
				var res = await api('/detect', { host: state.host });
				if (res.ok) return res;
			} catch (e) { /* هنوز پایین است */ }
		}
		throw new Error('مودم پس از ' + timeoutSec + ' ثانیه بالا نیامد');
	}

	async function runProvision() {
		$('cfg-progress').classList.remove('cfg-hidden');
		$('cfg-final').classList.add('cfg-hidden');
		$('cfg-final').innerHTML = '';

		try {
			// ۱) prepare.
			setStep('prepare', 'active');
			logLine(ConfigratorCfg.i18n.preparing);
			progressFake(5, 900);
			var prep = await api('/prepare', { host: state.host, profile_id: Number($('cfg-profile').value || 0) });
			stopFake(45);
			setStep('prepare', 'done');
			(prep.result.steps || []).forEach(logLine);
			if (prep.result.wifi) {
				state.wifi = prep.result.wifi;
			}

			// ۲) flash.
			setStep('flash', 'active');
			logLine(ConfigratorCfg.i18n.flashing);
			var fl = await api('/flash', { host: state.host });
			stopFake(55);
			setStep('flash', 'done');
			logLine(fl.result.message || 'فرمان ریبوت ارسال شد');

			// ۳) wait for reboot.
			setStep('wait', 'active');
			logLine(ConfigratorCfg.i18n.waiting);
			var back = await pollDetect(ConfigratorCfg.rebootTimeout || 240);
			setStep('wait', 'done');
			setProgress(90);
			logLine('مودم بالا آمد: ' + back.info.model);

			// ۴) verify.
			setStep('verify', 'active');
			logLine(ConfigratorCfg.i18n.verifying);
			var ver = await api('/verify', { host: state.host, profile_id: Number($('cfg-profile').value || 0) });
			setStep('verify', 'done');
			setProgress(100);
			if (ver.result.tr069) {
				logLine('TR-069 URL: ' + (ver.result.tr069.URL || '—'));
				logLine('تعداد WANها: ' + (ver.result.wans ? ver.result.wans.length : 0));
			}

			var okBox = el('div', 'cfg-card cfg-ok', ConfigratorCfg.i18n.done);
			$('cfg-final').appendChild(okBox);
			if (state.wifi) $('cfg-final').appendChild(wifiCard(state.wifi));
			$('cfg-final').classList.remove('cfg-hidden');
		} catch (e) {
			stopFake();
			['prepare', 'flash', 'wait', 'verify'].forEach(function (s) {
				var li = document.querySelector('#cfg-progress .cfg-steps li[data-step="' + s + '"]');
				if (li && li.classList.contains('active')) { li.classList.remove('active'); li.classList.add('fail'); }
			});
			logLine(ConfigratorCfg.i18n.failed + ': ' + e.message);
			$('cfg-final').appendChild(el('div', 'cfg-card cfg-err', ConfigratorCfg.i18n.failed + ' — ' + e.message));
			$('cfg-final').classList.remove('cfg-hidden');
		}
	}

	async function runDetect() {
		var box = $('cfg-detect-result');
		box.classList.remove('cfg-hidden', 'cfg-err');
		box.textContent = ConfigratorCfg.i18n.detecting;
		state.host = $('cfg-host').value.trim() || ConfigratorCfg.defaultIp;
		try {
			var res = await api('/detect', { host: state.host });
			state.info = res.info;
			box.innerHTML = '';
			box.appendChild(detectCard(res.info));
			showProfiles(res.model_id, res.profiles, res.user_profiles);
			$('cfg-apply').disabled = false;
		} catch (e) {
			box.textContent = ConfigratorCfg.i18n.notFound + ' (' + e.message + ')';
			box.classList.add('cfg-err');
			$('cfg-apply').disabled = true;
			showProfiles(0, []);
		}
	}

	document.addEventListener('DOMContentLoaded', function () {
		var btnDetect = $('cfg-detect');
		var btnPing = $('cfg-ping');
		var btnApply = $('cfg-apply');
		if (!btnDetect) return;
		loadToolmeta();
		btnPing.addEventListener('click', function () {
			btnPing.disabled = true;
			runPing().finally(function () { btnPing.disabled = false; });
		});
		btnDetect.addEventListener('click', function () {
			btnDetect.disabled = true;
			runDetect().finally(function () { btnDetect.disabled = false; });
		});
		btnApply.addEventListener('click', function () {
			btnApply.disabled = true;
			runProvision().finally(function () { btnApply.disabled = false; });
		});
	});
})();
