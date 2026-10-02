/**
 * Configrator — منطق صفحه ابزار.
 * جریان: detect → prepare (دریافت/ویرایش/استقرار کانفیگ) → flash (ریبوت) → polling detect → verify.
 */
(function () {
	'use strict';

	var state = { host: '', info: null, wifi: null };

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

	function logLine(text) {
		var box = $('cfg-progress-log');
		box.appendChild(el('div', null, text));
		box.scrollTop = box.scrollHeight;
	}

	function detectCard(info) {
		var card = el('div', 'cfg-card');
		card.appendChild(el('strong', null, 'مودم شناسایی شد: ' + info.model));
		var rows = [
			['نسخه سخت‌افزار', info.hw],
			['نسخه نرم‌افزار', info.sw],
			['وایفای', null === info.wifi ? 'در مرحله بعد بررسی می‌شود' : (info.wifi ? 'دارد' : 'ندارد')]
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
		var card = el('div', 'cfg-card cfg-wifi');
		card.appendChild(el('strong', null, ConfigratorCfg.i18n.wifiApplied));
		wifi.forEach(function (b, i) {
			var p = el('div', 'cfg-kv');
			p.appendChild(el('span', 'cfg-k', 'باند ' + (i + 1) + ' — '));
			p.appendChild(el('span', 'cfg-v', 'SSID: ' + b.ssid + ' | رمز: ' + b.pass));
			card.appendChild(p);
		});
		return card;
	}

	async function pollDetect(timeoutSec) {
		var deadline = Date.now() + timeoutSec * 1000;
		while (Date.now() < deadline) {
			await new Promise(function (r) { setTimeout(r, 6000); });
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
			var prep = await api('/prepare', { host: state.host });
			setStep('prepare', 'done');
			(prep.result.steps || []).forEach(logLine);
			if (prep.result.wifi) {
				state.wifi = prep.result.wifi;
				$('cfg-final').appendChild(wifiCard(prep.result.wifi));
			}

			// ۲) flash.
			setStep('flash', 'active');
			logLine(ConfigratorCfg.i18n.flashing);
			await api('/flash', { host: state.host });
			setStep('flash', 'done');

			// ۳) wait for reboot.
			setStep('wait', 'active');
			logLine(ConfigratorCfg.i18n.waiting);
			var back = await pollDetect(ConfigratorCfg.rebootTimeout || 240);
			setStep('wait', 'done');
			logLine('مودم بالا آمد: ' + back.info.model);

			// ۴) verify.
			setStep('verify', 'active');
			logLine(ConfigratorCfg.i18n.verifying);
			var ver = await api('/verify', { host: state.host });
			setStep('verify', 'done');
			logLine('TR-069 URL: ' + (ver.result.tr069 && ver.result.tr069.URL ? ver.result.tr069.URL : '—'));
			logLine('تعداد WANها: ' + (ver.result.wans ? ver.result.wans.length : 0));

			var okBox = el('div', 'cfg-card cfg-ok', ConfigratorCfg.i18n.done);
			$('cfg-final').prepend(okBox);
			$('cfg-final').classList.remove('cfg-hidden');
		} catch (e) {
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
			$('cfg-apply').disabled = false;
		} catch (e) {
			box.textContent = ConfigratorCfg.i18n.notFound + ' (' + e.message + ')';
			box.classList.add('cfg-err');
			$('cfg-apply').disabled = true;
		}
	}

	document.addEventListener('DOMContentLoaded', function () {
		var btnDetect = $('cfg-detect');
		var btnApply = $('cfg-apply');
		if (!btnDetect) return;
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
