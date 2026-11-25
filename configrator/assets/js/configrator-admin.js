/**
 * Configrator — پنل مدیریت: مدل‌های مودم، پروفایل‌های تنظیمات، لاگ‌ها.
 * همه تعامل‌ها از طریق REST (configrator/v1) با X-WP-Nonce.
 */
(function () {
        'use strict';

        var C = window.ConfigratorAdminCfg || {};
        var $ = function (sel, root) { return (root || document).querySelector(sel); };

        function el(tag, cls, text) {
                var e = document.createElement(tag);
                if (cls) e.className = cls;
                if (text !== undefined && text !== null) e.textContent = text;
                return e;
        }

        // کپی متن یک input به کلیپ‌بورد (با fallback برای محیط‌های بدون Clipboard API).
        function copyText(inputEl, T) {
                inputEl.select();
                inputEl.setSelectionRange(0, String(inputEl.value || '').length);
                var done = function () {
                        if (T) { try { alert(T('copied')); } catch (e) {} }
                };
                var fallback = function () {
                        try {
                                document.execCommand('copy');
                                done();
                        } catch (e2) {
                                if (T) { try { alert(T('copy_failed')); } catch (e3) {} }
                        }
                };
                if (navigator.clipboard && navigator.clipboard.writeText) {
                        navigator.clipboard.writeText(String(inputEl.value || '')).then(done, fallback);
                } else {
                        fallback();
                }
        }

        function makeCopyBtn(inputEl, T) {
                var b = el('button', 'cfg-btn', T ? T('copy') : 'Copy');
                b.type = 'button';
                b.addEventListener('click', function () { copyText(inputEl, T); });
                return b;
        }

        async function api(path, body, method) {
                var opts = {
                        method: method || 'GET',
                        headers: { 'X-WP-Nonce': C.nonce, 'Content-Type': 'application/json' },
                        credentials: 'same-origin'
                };
                if (body) opts.body = JSON.stringify(body);
                var res = await fetch(C.rest + path, opts);
                var json = await res.json();
                if (json && json.code && !json.ok) throw new Error(json.message || 'خطای ناشناخته');
                return json;
        }

        function progressShow(box, on) {
                box.classList.toggle('cfg-hidden', !on);
                var bar = box.querySelector('.cfg-progress-bar');
                if (on) { bar.style.width = '5%'; }
        }
        function progressSet(box, pct) {
                var bar = box.querySelector('.cfg-progress-bar');
                if (bar) bar.style.width = Math.max(5, Math.min(100, pct)) + '%';
        }
        function logLine(box, text) {
                box.classList.remove('cfg-hidden');
                box.appendChild(el('div', null, text));
                box.scrollTop = box.scrollHeight;
        }

        /* ================= صفحه مدل‌های مودم ================= */

        function initModelsPage() {
                var btn = $('#cfg-disc-run');
                var hostInp = $('#cfg-disc-host');
                var prog = $('#cfg-disc-progress');
                var log = $('#cfg-disc-log');
                var result = $('#cfg-disc-result');
                if (!btn) return;

                // شبیه‌سازی پیشرفت تا دریافت پاسخ (عملیات چند ثانیه طول می‌کشد).
                var fakeTimer = null;
                function fakeStart() {
                        var pct = 5;
                        fakeTimer = setInterval(function () { pct = Math.min(90, pct + 4); progressSet(prog, pct); }, 700);
                }
                function fakeStop(pct) {
                        clearInterval(fakeTimer);
                        progressSet(prog, pct || 100);
                        setTimeout(function () { progressShow(prog, false); }, 900);
                }

                btn.addEventListener('click', async function () {
                        btn.disabled = true;
                        result.classList.add('cfg-hidden');
                        result.innerHTML = '';
                        log.innerHTML = '';
                        progressShow(prog, true);
                        fakeStart();
                        logLine(log, 'در حال شناسایی مودم ' + hostInp.value + ' ... (ورود تلنت، خواندن درخت کانفیگ، تحلیل ساختار)');
                        try {
                                var res = await api('/discover', { host: hostInp.value }, 'POST');
                                var d = res.discovery;
                                logLine(log, 'مدل: ' + d.info.model + ' | فریمور: ' + (d.info.sw || '—') + ' | وایفای: ' + (d.info.wifi ? 'دارد' : 'ندارد'));
                                logLine(log, 'کانفیگ: ' + d.config.main + ' (بکاپ خوانا: ' + d.config.backup + ')');
                                logLine(log, 'گروه‌های تنظیمات شناسایی‌شده: ' + d.schema.groups.map(function (g) { return g.title; }).join('، '));
                                logLine(log, 'انجام شد — فرم زیر را بررسی و ذخیره کنید.');
                                fakeStop(100);
                                renderDiscoverForm(d);
                        } catch (e) {
                                logLine(log, 'خطا: ' + e.message);
                                fakeStop(30);
                        } finally {
                                btn.disabled = false;
                        }
                });

                function renderDiscoverForm(d) {
                        result.classList.remove('cfg-hidden');
                        result.innerHTML = '';
                        var card = el('div', 'cfg-card');
                        card.appendChild(el('h2', null, 'نتیجه شناسایی — بررسی و ذخیره مدل'));
                        var grid = el('div', 'cfg-form-grid');

                        function field(labelText, input) {
                                var wrap = el('div', 'cfg-field');
                                var lbl = el('label', null, labelText);
                                wrap.appendChild(lbl);
                                wrap.appendChild(input);
                                return wrap;
                        }
                        function inputText(id, val, readonly) {
                                var i = el('input', 'cfg-input');
                                i.type = 'text'; i.id = id; i.value = val || '';
                                if (readonly) i.readOnly = true;
                                return i;
                        }

                        grid.appendChild(field('برند (مثلاً Zoltrix، هوآوی، TP-Link...)', inputText('cfg-m-brand', d.suggested.brand)));
                        grid.appendChild(field('مدل پایه (از CLI خوانده شد)', inputText('cfg-m-base', d.suggested.base_model, true)));
                        grid.appendChild(field('نام نمایشی', inputText('cfg-m-display', d.suggested.display_name)));
                        grid.appendChild(field('فریمور شناسایی‌شده', inputText('cfg-m-sw', d.info.sw || '', true)));
                        var wifiSel = el('select', 'cfg-input');
                        [['', 'خودکار (از کانفیگ)'], ['1', 'وایفای‌دار'], ['0', 'بدون وایفای']].forEach(function (o) {
                                var op = el('option', null, o[1]); op.value = o[0];
                                if (String(d.suggested.wifi) === o[0]) op.selected = true;
                                wifiSel.appendChild(op);
                        });
                        grid.appendChild(field('وایفای', wifiSel));
                        card.appendChild(grid);

                        var hiddenEngine = inputText('cfg-m-engine', d.suggested.engine, true); hiddenEngine.style.display = 'none';
                        card.appendChild(hiddenEngine);
                        var hiddenMain = inputText('cfg-m-main', d.config.main, true); hiddenMain.style.display = 'none';
                        card.appendChild(hiddenMain);
                        var hiddenBak = inputText('cfg-m-bak', d.config.backup, true); hiddenBak.style.display = 'none';
                        card.appendChild(hiddenBak);

                        // پیش‌نمایش گروه‌های تنظیمات.
                        var groupsBox = el('div', 'cfg-groups-preview');
                        d.schema.groups.forEach(function (g) {
                                var gEl = el('div', 'cfg-group');
                                gEl.appendChild(el('strong', null, g.title));
                                if (g.description) gEl.appendChild(el('div', 'cfg-hint', g.description));
                                var ul = el('ul');
                                (g.fields || []).forEach(function (f) {
                                        var val = f.value === '' ? '—' : (f.type === 'secret' ? '【مخفی】' : f.value);
                                        ul.appendChild(el('li', null, f.label + ': ' + val));
                                });
                                gEl.appendChild(ul);
                                groupsBox.appendChild(gEl);
                        });
                        card.appendChild(el('div', null, 'تنظیمات قابل تعریف در پروفایل‌های این مدل (مقادیر فعلی مودم به‌عنوان پیش‌فرض ثبت می‌شود):'));
                        card.appendChild(groupsBox);

                        // مستندات تولیدشده.
                        var docsDetails = el('details');
                        docsDetails.appendChild(el('summary', null, 'مستندات فنی این مدل (تولید خودکار — در صفحه پروفایل هم قابل مشاهده است)'));
                        var pre = el('pre', 'cfg-docs', d.docs);
                        docsDetails.appendChild(pre);
                        card.appendChild(docsDetails);

                        var saveBtn = el('button', 'cfg-btn cfg-primary', 'ذخیره مدل');
                        saveBtn.type = 'button';
                        saveBtn.addEventListener('click', async function () {
                                saveBtn.disabled = true;
                                try {
                                        await api('/models', {
                                                brand: $('#cfg-m-brand', card).value,
                                                base_model: $('#cfg-m-base', card).value,
                                                display_name: $('#cfg-m-display', card).value,
                                                wifi: '' === wifiSel.value ? null : Number(wifiSel.value),
                                                engine: $('#cfg-m-engine', card).value,
                                                config_main: $('#cfg-m-main', card).value,
                                                config_backup: $('#cfg-m-bak', card).value,
                                                sw_hint: $('#cfg-m-sw', card).value,
                                                schema: d.schema,
                                                docs: d.docs
                                        }, 'POST');
                                        logLine(log, 'مدل ذخیره شد.');
                                        loadModelsList();
                                        saveBtn.disabled = false;
                                } catch (e2) {
                                        alert('ذخیره ناموفق: ' + e2.message);
                                        saveBtn.disabled = false;
                                }
                        });
                        card.appendChild(saveBtn);
                        result.appendChild(card);
                }

                async function loadModelsList() {
                        var box = $('#cfg-models-list');
                        try {
                                var res = await api('/models');
                                box.innerHTML = '';
                                if (!res.models.length) {
                                        box.appendChild(el('p', 'cfg-hint', 'هنوز مدلی ثبت نشده است. مودم را وصل کنید و از بالا «شناسایی خودکار» بزنید.'));
                                        return;
                                }
                                var table = el('table', 'widefat striped');
                                table.innerHTML = '<thead><tr><th>نام نمایشی</th><th>برند</th><th>مدل پایه</th><th>فریمور</th><th>وایفای</th><th>عملیات</th></tr></thead>';
                                var tbody = el('tbody');
                                res.models.forEach(function (m) {
                                        var tr = el('tr');
                                        [m.display_name, m.brand, m.base_model, m.sw_hint, (m.wifi === '1' ? 'دارد' : (m.wifi === '0' ? 'ندارد' : 'خودکار'))].forEach(function (v) {
                                                tr.appendChild(el('td', null, String(v || '—')));
                                        });
                                        var td = el('td');
                                        var docsBtn = el('button', 'cfg-btn', 'مستندات');
                                        docsBtn.type = 'button';
                                        docsBtn.addEventListener('click', function () { showModelDocs(m); });
                                        td.appendChild(docsBtn);
                                        var delBtn = el('button', 'cfg-btn cfg-danger', 'حذف');
                                        delBtn.type = 'button';
                                        delBtn.style.marginRight = '6px';
                                        delBtn.addEventListener('click', async function () {
                                                if (!confirm('حذف مدل «' + m.display_name + '» و همه پروفایل‌هایش؟')) return;
                                                await api('/models/' + m.id, null, 'DELETE');
                                                loadModelsList();
                                        });
                                        td.appendChild(delBtn);
                                        tr.appendChild(td);
                                        tbody.appendChild(tr);
                                });
                                table.appendChild(tbody);
                                box.appendChild(table);
                        } catch (e) {
                                box.innerHTML = '';
                                box.appendChild(el('p', 'cfg-err', 'خطا در بارگذاری مدل‌ها: ' + e.message));
                        }
                }

                function showModelDocs(m) {
                        var overlay = el('div', 'cfg-overlay');
                        var box = el('div', 'cfg-modal');
                        box.appendChild(el('h2', null, 'مستندات ' + m.display_name));
                        var pre = el('pre', 'cfg-docs', m.docs || 'مستنداتی ثبت نشده است.');
                        box.appendChild(pre);
                        var schema = m.schema_json ? JSON.parse(m.schema_json) : null;
                        if (schema && schema.groups) {
                                box.appendChild(el('h3', null, 'اسکیمای تنظیمات قابل تعریف در پروفایل‌ها'));
                                schema.groups.forEach(function (g) {
                                        var gEl = el('div', 'cfg-group');
                                        gEl.appendChild(el('strong', null, g.title));
                                        var ul = el('ul');
                                        (g.fields || []).forEach(function (f) {
                                                ul.appendChild(el('li', null, f.label + ' — نوع: ' + f.type + (f.hint ? ' — ' + f.hint : '')));
                                        });
                                        gEl.appendChild(ul);
                                        box.appendChild(gEl);
                                });
                        }
                        var close = el('button', 'cfg-btn', 'بستن');
                        close.type = 'button';
                        close.addEventListener('click', function () { document.body.removeChild(overlay); });
                        box.appendChild(close);
                        overlay.appendChild(box);
                        document.body.appendChild(overlay);
                        overlay.addEventListener('click', function (ev) { if (ev.target === overlay) document.body.removeChild(overlay); });
                }

                // v0.21.0 — آپلود فایل کانفیگ → ساخت مدل آزمایشی (#آزمایشی).
                var upBtn = $('#cfg-bundle-upload');
                if (upBtn) {
                        upBtn.addEventListener('click', async function () {
                                var res = $('#cfg-bundle-result');
                                res.classList.remove('cfg-hidden');
                                var model = ($('#cfg-bundle-model').value || '').trim();
                                var fileInput = $('#cfg-bundle-file');
                                if (!model) { res.textContent = '✗ نام مدل (Base Model) الزامی است.'; return; }
                                if (!fileInput || !fileInput.files || !fileInput.files.length) { res.textContent = '✗ فایل کانفیگ XML را انتخاب کنید.'; return; }
                                res.textContent = 'در حال آپلود…';
                                var fd = new FormData();
                                fd.append('bundle', fileInput.files[0]);
                                fd.append('base_model', model);
                                fd.append('display_name', ($('#cfg-bundle-display').value || '').trim());
                                fd.append('sw_hint', ($('#cfg-bundle-sw').value || '').trim());
                                try {
                                        var r = await fetch(C.rest + '/models/bundle', {
                                                method: 'POST',
                                                headers: { 'X-WP-Nonce': C.nonce },
                                                credentials: 'same-origin',
                                                body: fd
                                        });
                                        var j = await r.json();
                                        if (j && j.ok) {
                                                res.textContent = '✔ مدل آزمایشی «' + model + ' #آزمایشی» ذخیره شد — در اپ، پس از sync همین مدل را انتخاب و اعمال کنید.';
                                                loadModelsList();
                                        } else {
                                                res.textContent = '✗ ' + ((j && j.message) || 'خطای ناشناخته');
                                        }
                                } catch (e) {
                                        res.textContent = '✗ ' + e.message;
                                }
                        });
                }

                loadModelsList();
        }

        /* ================= صفحه پروفایل‌ها ================= */

        var profileCtx = { models: [], currentModel: null, editing: null };

        function initProfilesPage() {
                if (!$('#cfg-profiles-page')) return;
                var sel = $('#cfg-prof-model');
                $('#cfg-prof-new').addEventListener('click', function () {
                        if (!profileCtx.currentModel) { alert('ابتدا مدل را انتخاب کنید.'); return; }
                        openEditor(null);
                });
                api('/models').then(function (res) {
                        profileCtx.models = res.models || [];
                        sel.innerHTML = '';
                        if (!profileCtx.models.length) {
                                sel.appendChild(el('option', null, '— ابتدا از صفحه «مدل‌های مودم» مدلی ثبت کنید —'));
                                return;
                        }
                        profileCtx.models.forEach(function (m) {
                                var op = el('option', null, m.display_name);
                                op.value = m.id;
                                sel.appendChild(op);
                        });
                        loadProfileList();
                });
                sel.addEventListener('change', loadProfileList);
        }

        async function loadProfileList() {
                var mid = Number($('#cfg-prof-model').value || 0);
                profileCtx.currentModel = profileCtx.models.find(function (m) { return Number(m.id) === mid; }) || null;
                var box = $('#cfg-prof-list');
                box.innerHTML = '';
                $('#cfg-prof-editor').classList.add('cfg-hidden');
                if (!mid) return;
                var res = await api('/profiles?model_id=' + mid);
                if (!res.profiles.length) {
                        box.appendChild(el('p', 'cfg-hint', 'برای این مدل هنوز پروفایلی ثبت نشده است.'));
                        return;
                }
                var table = el('table', 'widefat striped');
                table.innerHTML = '<thead><tr><th>نام پروفایل</th><th>پیش‌فرض</th><th>عملیات</th></tr></thead>';
                var tbody = el('tbody');
                res.profiles.forEach(function (p) {
                        var tr = el('tr');
                        tr.appendChild(el('td', null, p.name));
                        tr.appendChild(el('td', null, p.is_default ? '✓' : '—'));
                        var td = el('td');
                        var edit = el('button', 'cfg-btn', 'ویرایش');
                        edit.type = 'button';
                        edit.addEventListener('click', function () { openEditor(p); });
                        td.appendChild(edit);
                        if (p.is_default) {
                                // v0.12.0 — بازگرداندن پروفایل پیش‌فرض به مقادیر استاندارد یارا.
                                var reset = el('button', 'cfg-btn', 'بازنشانی به یارا');
                                reset.type = 'button';
                                reset.style.marginRight = '6px';
                                reset.title = 'همهٔ مقادیر این پروفایل با تنظیمات استاندارد یارا (از جمله صوت) بازنویسی می‌شود.';
                                reset.addEventListener('click', async function () {
                                        if (!confirm('همهٔ مقادیر پروفایل «' + p.name + '» با مقادیر استاندارد یارا بازنویسی شود؟')) return;
                                        reset.disabled = true;
                                        try {
                                                await api('/profiles/reset-default', { model_id: profileCtx.currentModel.id }, 'POST');
                                                loadProfileList();
                                        } catch (e) {
                                                alert('بازنشانی ناموفق: ' + e.message);
                                        } finally {
                                                reset.disabled = false;
                                        }
                                });
                                td.appendChild(reset);
                        }
                        var del = el('button', 'cfg-btn cfg-danger', 'حذف');
                        del.type = 'button';
                        del.style.marginRight = '6px';
                        del.addEventListener('click', async function () {
                                if (!confirm('حذف پروفایل «' + p.name + '»؟')) return;
                                await api('/profiles/' + p.id, null, 'DELETE');
                                loadProfileList();
                        });
                        td.appendChild(del);
                        tr.appendChild(td);
                        tbody.appendChild(tr);
                });
                table.appendChild(tbody);
                box.appendChild(table);
        }

        function fieldInput(f, value) {
                var val = (value !== undefined && value !== null && value !== '') ? value : (f.value || '');
                if ('secret' === f.type && value === undefined) val = f.value || '';
                var inp;
                if ('bool' === f.type) {
                        inp = el('input'); inp.type = 'checkbox'; inp.value = '1';
                        inp.checked = ('1' === String(val) || val === true);
                } else if ('select' === f.type) {
                        inp = el('select');
                        (f.options || []).forEach(function (o) {
                                var op = el('option', null, o); op.value = o;
                                if (String(val) === String(o)) op.selected = true;
                                inp.appendChild(op);
                        });
                } else if ('number' === f.type) {
                        inp = el('input'); inp.type = 'number'; inp.value = val;
                } else {
                        inp = el('input'); inp.type = 'text'; inp.value = val;
                        if ('secret' === f.type) { inp.type = 'password'; inp.autocomplete = 'new-password'; }
                }
                inp.className = 'cfg-input';
                inp.dataset.fieldId = f.id;
                inp.dataset.fieldType = f.type;
                return inp;
        }

        function collectForm(schema, root, existing) {
                var data = existing ? JSON.parse(JSON.stringify(existing)) : {};
                root.querySelectorAll('[data-field-id]').forEach(function (inp) {
                        var key = inp.dataset.groupId + '.' + inp.dataset.fieldId;
                        if ('checkbox' === inp.type) {
                                data[key] = inp.checked ? '1' : '0';
                        } else {
                                data[key] = inp.value;
                        }
                });
                return data;
        }

        function openEditor(profile) {
                var model = profileCtx.currentModel;
                var schema = model && model.schema_json ? JSON.parse(model.schema_json) : null;
                var editor = $('#cfg-prof-editor');
                editor.innerHTML = '';
                if (!schema || !schema.groups) {
                        editor.appendChild(el('p', 'cfg-err', 'این مدل اسکیمای تنظیمات ندارد. ابتدا آن را با «شناسایی خودکار» بازسازی کنید.'));
                        editor.classList.remove('cfg-hidden');
                        return;
                }
                profileCtx.editing = profile;
                var existing = profile && profile.data_json ? JSON.parse(profile.data_json) : {};
                var card = el('div', 'cfg-card');

                var head = el('h2', null, profile ? 'ویرایش پروفایل: ' + profile.name : 'پروفایل جدید برای ' + model.display_name);
                card.appendChild(head);

                var nameRow = el('div', 'cfg-row');
                nameRow.appendChild(el('label', null, 'نام پروفایل:'));
                var nameInp = el('input', 'cfg-input'); nameInp.type = 'text'; nameInp.id = 'cfg-prof-name';
                nameInp.value = profile ? profile.name : '';
                nameInp.placeholder = 'مثلاً: تنظیمات پیش‌فرض، مرکز ۱، مرکز ۲';
                nameRow.appendChild(nameInp);
                var defWrap = el('label'); defWrap.style.marginRight = '14px';
                var defChk = el('input'); defChk.type = 'checkbox'; defChk.id = 'cfg-prof-default'; defChk.value = '1';
                defChk.checked = profile && profile.is_default;
                defWrap.appendChild(defChk);
                defWrap.appendChild(el('span', null, ' پروفایل پیش‌فرض این مدل'));
                nameRow.appendChild(defWrap);
                card.appendChild(nameRow);

                // فرم داینامیک از اسکیما (مقادیر پیش‌فرض = مقادیر خوانده‌شده از مودم در زمان تعریف مدل).
                schema.groups.forEach(function (g) {
                        var gEl = el('div', 'cfg-group');
                        gEl.appendChild(el('strong', null, g.title));
                        if (g.applies_if === 'wifi' && model.wifi === '0') {
                                gEl.appendChild(el('div', 'cfg-hint', 'این مدل وایفای ندارد — این گروه در عملیات اعمال نمی‌شود.'));
                        }
                        if (g.description) gEl.appendChild(el('div', 'cfg-hint', g.description));
                        (g.fields || []).forEach(function (f) {
                                var row = el('div', 'cfg-field-row');
                                var lbl = el('label', null, f.label);
                                if (f.hint) lbl.title = f.hint;
                                row.appendChild(lbl);
                                var curVal = existing[g.id + '.' + f.id];
                                var inp = fieldInput(f, curVal);
                                inp.dataset.groupId = g.id;
                                row.appendChild(inp);
                                if (f.hint) row.appendChild(el('span', 'cfg-hint', f.hint));
                                gEl.appendChild(row);
                        });
                        card.appendChild(gEl);
                });

                var actions = el('div', 'cfg-row');
                var save = el('button', 'cfg-btn cfg-primary', 'ذخیره پروفایل');
                save.type = 'button';
                var auto = el('button', 'cfg-btn', 'شناسایی خودکار تنظیمات از مودم متصل');
                auto.type = 'button';
                auto.title = 'مودم همین مدل را به این سیستم وصل کنید؛ مقادیر فعلی مودم خوانده و در فرم قرار می‌گیرد.';
                var cancel = el('button', 'cfg-btn', 'انصراف');
                cancel.type = 'button';
                actions.appendChild(save);
                actions.appendChild(auto);
                actions.appendChild(cancel);
                card.appendChild(actions);

                var prog = el('div', 'cfg-progress cfg-hidden'); prog.innerHTML = '<div class="cfg-progress-bar"></div>';
                card.appendChild(prog);
                var log = el('div', 'cfg-log cfg-hidden');
                card.appendChild(log);

                cancel.addEventListener('click', function () { editor.classList.add('cfg-hidden'); });

                // شناسایی خودکار: خواندن مقادیر فعلی مودم متصل و پر کردن فرم.
                auto.addEventListener('click', async function () {
                        auto.disabled = true;
                        progressShow(prog, true);
                        progressSet(prog, 40);
                        var hostInput = document.getElementById('cfg-autodisc-host');
                        logLine(log, 'در حال خواندن تنظیمات فعلی مودم متصل (' + (hostInput ? hostInput.value : '') + ')...');
                        try {
                                var res = await api('/discover', { host: hostInput ? hostInput.value : '' }, 'POST');
                                var d = res.discovery;
                                // مقادیر خوانده‌شده را در فیلدهای همان گروه‌ها بریز.
                                d.schema.groups.forEach(function (g) {
                                        (g.fields || []).forEach(function (f) {
                                                var inp = editor.querySelector('[data-group-id="' + g.id + '"][data-field-id="' + f.id + '"]');
                                                if (!inp) return;
                                                if ('checkbox' === inp.type) inp.checked = ('1' === String(f.value));
                                                else inp.value = f.value || '';
                                        });
                                });
                                logLine(log, 'تنظیمات فعلی مودم (' + d.info.model + ') در فرم قرار گرفت. برای ذخیره، «ذخیره پروفایل» را بزنید.');
                                progressSet(prog, 100);
                                setTimeout(function () { progressShow(prog, false); }, 800);
                        } catch (e) {
                                logLine(log, 'خطا: ' + e.message);
                                progressSet(prog, 30);
                                setTimeout(function () { progressShow(prog, false); }, 800);
                        } finally {
                                auto.disabled = false;
                        }
                });

                save.addEventListener('click', async function () {
                        var name = nameInp.value.trim();
                        if (!name) { alert('نام پروفایل را وارد کنید.'); return; }
                        save.disabled = true;
                        try {
                                await api('/profiles', {
                                        id: profile ? profile.id : 0,
                                        model_id: model.id,
                                        name: name,
                                        is_default: defChk.checked ? 1 : 0,
                                        data: collectForm(schema, editor, existing)
                                }, 'POST');
                                editor.classList.add('cfg-hidden');
                                loadProfileList();
                        } catch (e) {
                                alert('ذخیره ناموفق: ' + e.message);
                        } finally {
                                save.disabled = false;
                        }
                });

                editor.appendChild(card);
                editor.classList.remove('cfg-hidden');
                editor.scrollIntoView({ behavior: 'smooth' });
        }

        /* ================= صفحه لاگ‌ها ================= */

        function initLogsPage() {
                var sel = $('#cfg-log-select');
                var box = $('#cfg-log-content');
                if (!sel) return;
                var T = function (k) { return (window.ConfigratorAdminCfg.i18n && window.ConfigratorAdminCfg.i18n[k]) || k; };
                async function load() {
                        var res = await api('/logs');
                        sel.innerHTML = '';
                        if (!res.logs.length) {
                                sel.appendChild(el('option', null, 'لاگی موجود نیست'));
                                box.textContent = 'هنوز عملیاتی ثبت نشده است.';
                                return;
                        }
                        res.logs.forEach(function (l) {
                                var op = el('option', null, l.id + ' (' + Math.round(l.size / 1024) + 'KB)');
                                op.value = l.id;
                                sel.appendChild(op);
                        });
                        await show(sel.value || res.logs[0].id);
                }
                async function show(id) {
                        if (!id) return;
                        var res = await api('/logs?id=' + encodeURIComponent(id));
                        box.textContent = res.content || '—';
                }
                // v0.16.4 — حذف لاگ جاری / همهٔ لاگ‌ها (درخواست مالک).
                var delOne = el('button', 'cfg-btn cfg-danger', T('log_delete_one'));
                delOne.type = 'button';
                delOne.addEventListener('click', async function () {
                        var id = sel.value;
                        if (!id) return;
                        if (!confirm(T('log_delete_one_confirm').replace('%s', id))) return;
                        await api('/logs/delete', { id: id }, 'POST');
                        load();
                });
                var delAll = el('button', 'cfg-btn cfg-danger', T('log_delete_all'));
                delAll.type = 'button'; delAll.style.marginInlineStart = '6px';
                delAll.addEventListener('click', async function () {
                        if (!confirm(T('log_delete_all_confirm'))) return;
                        await api('/logs/delete', {}, 'POST');
                        load();
                });
                sel.parentNode.appendChild(delOne);
                sel.parentNode.appendChild(delAll);
                sel.addEventListener('change', function () { show(sel.value); });
                $('#cfg-log-refresh').addEventListener('click', load);
                load();
        }

        /* ================= صفحه بکاپ‌ها و بازیابی ================= */

        function initBackupsPage() {
                if (!$('#cfg-backups-page')) return;
                var page = $('#cfg-backups-page');
                var dlNonce = page.dataset.dlnonce || '';
                var remoteBox = $('#cfg-bk-remote-list');
                var adminPost = (window.ConfigratorAdminUrls && window.ConfigratorAdminUrls.admin) || '/wp-admin/admin-post.php';

                function dlUrl(action, params) {
                        var u = new URL(adminPost, location.href);
                        u.searchParams.set('action', action);
                        Object.keys(params || {}).forEach(function (k) { u.searchParams.set(k, params[k]); });
                        u.searchParams.set('_wpnonce', dlNonce);
                        return u.toString();
                }

                async function load() {
                        var listBox = $('#cfg-bk-list');
                        var fwBox = $('#cfg-fw-list');
                        listBox.innerHTML = '<p>در حال بارگذاری…</p>';
                        try {
                                var res = await api('/backups');
                                // باندل‌ها.
                                listBox.innerHTML = '';
                                if (!res.bundles.length) {
                                        listBox.appendChild(el('p', 'cfg-hint', 'هنوز باندلی ساخته نشده است. با اولین عملیات پیکربندی، باندل بکاپ ساخته می‌شود.'));
                                } else {
                                        var t = el('table', 'widefat striped');
                                        t.innerHTML = '<thead><tr><th>انتخاب</th><th>شناسه</th><th>میزبان</th><th>مدل</th><th>عملیات</th><th>تاریخ</th><th>حجم</th><th>عملیات</th></tr></thead>';
                                        var tb = el('tbody');
                                        res.bundles.forEach(function (b) {
                                                var m = b.meta || {};
                                                var tr = el('tr');
                                                // v0.16.4 — چک‌باکس انتخاب برای حذف گروهی (درخواست مالک).
                                                var tdChk = el('td');
                                                var chk = document.createElement('input');
                                                chk.type = 'checkbox'; chk.className = 'cfg-bk-chk'; chk.value = b.id;
                                                tdChk.appendChild(chk);
                                                tr.appendChild(tdChk);
                                                [b.id, m.host || '—', m.model || '—', m.op || '—', m.created || '—', Math.round(b.size / 1024) + 'KB'].forEach(function (v) {
                                                        tr.appendChild(el('td', null, String(v)));
                                                });
                                                var td = el('td');
                                                var dl = el('a', 'cfg-btn', 'دانلود');
                                                dl.href = dlUrl('configrator_download_bundle', { id: b.id });
                                                td.appendChild(dl);
                                                var rs = el('button', 'cfg-btn cfg-primary', 'بازگردانی');
                                                rs.type = 'button';
                                                rs.style.marginRight = '6px';
                                                rs.addEventListener('click', function () { doRestore(b, rs); });
                                                td.appendChild(rs);
                                                var del = el('button', 'cfg-btn cfg-danger', 'حذف');
                                                del.type = 'button';
                                                del.style.marginRight = '6px';
                                                del.addEventListener('click', async function () {
                                                        if (!confirm('حذف باندل ' + b.id + '؟')) return;
                                                        await api('/backups/delete', { id: b.id }, 'POST');
                                                        load();
                                                });
                                                td.appendChild(del);
                                                tr.appendChild(td);
                                                tb.appendChild(tr);
                                        });
                                        t.appendChild(tb);
                                        listBox.appendChild(t);
                                        // v0.16.4 — نوار حذف گروهی (درخواست مالک).
                                        var bar = el('div'); bar.style.marginTop = '8px'; bar.style.display = 'flex'; bar.style.gap = '6px'; bar.style.alignItems = 'center';
                                        var selAll = el('button', 'cfg-btn', 'انتخاب همه');
                                        selAll.type = 'button';
                                        selAll.addEventListener('click', function () {
                                                listBox.querySelectorAll('.cfg-bk-chk').forEach(function (c) { c.checked = true; });
                                        });
                                        var delSel = el('button', 'cfg-btn cfg-danger', 'حذف موارد انتخاب‌شده');
                                        delSel.type = 'button';
                                        delSel.addEventListener('click', async function () {
                                                var ids = [];
                                                listBox.querySelectorAll('.cfg-bk-chk:checked').forEach(function (c) { ids.push(c.value); });
                                                if (!ids.length) { alert('اول باندل‌ها را انتخاب کنید.'); return; }
                                                if (!confirm('حذف ' + ids.length + ' باندل انتخاب‌شده؟')) return;
                                                await api('/backups/delete-batch', { ids: ids }, 'POST');
                                                load();
                                        });
                                        bar.appendChild(selAll); bar.appendChild(delSel);
                                        listBox.appendChild(bar);
                                }
                                // فریمورها.
                                fwBox.innerHTML = '';
                                if (!res.firmware.length) {
                                        fwBox.appendChild(el('p', 'cfg-hint', 'آرشیو فریموری ثبت نشده است (با اولین عملیات با بکاپ فریمور فعال ساخته می‌شود).'));
                                } else {
                                        var ft = el('table', 'widefat striped');
                                        ft.innerHTML = '<thead><tr><th>شناسه (مدل-نسخه)</th><th>حجم</th><th>تاریخ</th><th>عملیات</th></tr></thead>';
                                        var ftb = el('tbody');
                                        res.firmware.forEach(function (f) {
                                                var tr = el('tr');
                                                [f.fwid, Math.round(f.size / 1024 / 1024 * 10) / 10 + 'MB', new Date(f.mtime * 1000).toLocaleString()].forEach(function (v) {
                                                        tr.appendChild(el('td', null, String(v)));
                                                });
                                                var td = el('td');
                                                var dl = el('a', 'cfg-btn', 'دانلود');
                                                dl.href = dlUrl('configrator_download_firmware', { fwid: f.fwid });
                                                td.appendChild(dl);
                                                tr.appendChild(td);
                                                ftb.appendChild(tr);
                                        });
                                        ft.appendChild(ftb);
                                        fwBox.appendChild(ft);
                                }
                        } catch (e) {
                                listBox.innerHTML = '';
                                listBox.appendChild(el('p', 'cfg-err', 'خطا: ' + e.message));
                        }
                }

                async function doRestore(bundle, btn) {
                        var host = ($('#cfg-restore-host') || {}).value || '';
                        if (!host) { alert('آدرس مودم مقصد را وارد کنید.'); return; }
                        if (!confirm('بازگردانی باندل ' + bundle.id + ' روی مودم ' + host + '؟\nمودم ریبوت می‌شود. وضعیت فعلی قبل از بازگردانی بکاپ گرفته می‌شود.')) return;
                        btn.disabled = true;
                        var prog = el('div', 'cfg-progress'); prog.innerHTML = '<div class="cfg-progress-bar"></div>';
                        var log = el('div', 'cfg-log');
                        btn.parentNode.parentNode.appendChild(prog);
                        btn.parentNode.parentNode.appendChild(log);
                        var pct = 10;
                        var timer = setInterval(function () { pct = Math.min(88, pct + 3); prog.firstChild.style.width = pct + '%'; }, 1500);
                        try {
                                var res = await api('/backups/restore', { id: bundle.id, host: host }, 'POST');
                                (res.steps || []).forEach(function (s) { log.appendChild(el('div', null, s)); });
                                prog.firstChild.style.width = '60%';
                                log.appendChild(el('div', null, 'در انتظار بالا آمدن مودم...'));
                                var back = false;
                                for (var i = 0; i < 40; i++) {
                                        await new Promise(function (r) { setTimeout(r, 8000); });
                                        try {
                                                var d = await api('/detect', { host: host });
                                                if (d.ok) { back = true; break; }
                                        } catch (e2) { /* هنوز پایین است */ }
                                }
                                clearInterval(timer);
                                prog.firstChild.style.width = '100%';
                                log.appendChild(el('div', null, back ? 'مودم بالا آمد — بازگردانی کامل شد.' : 'مودم در مهلت مقرر بالا نیامد — لاگ عملیات را بررسی کنید.'));
                        } catch (e) {
                                clearInterval(timer);
                                log.appendChild(el('div', null, 'خطا: ' + e.message));
                                prog.firstChild.style.width = '30%';
                        } finally {
                                btn.disabled = false;
                        }
                }

                function renderRemote() {
                        if (!remoteBox) return;
                        api('/backups').then(function (res2) {
                                remoteBox.innerHTML = '';
                                var items = res2.remote || [];
                                if (!items.length) {
                                        remoteBox.appendChild(el('p', 'cfg-hint', 'بکاپ آپلودی ثبت نشده است — برنامهٔ دسکتاپ پس از هر عملیات (وقتی آنلاین است) باندل را با سریال مودم اینجا آپلود می‌کند.'));
                                        return;
                                }
                                var rt = el('table', 'widefat striped');
                                rt.innerHTML = '<thead><tr><th>انتخاب</th><th>فایل</th><th>سریال مودم</th><th>مدل</th><th>کاربر</th><th>تاریخ</th><th>حجم</th><th>عملیات</th></tr></thead>';
                                var rtb = el('tbody');
                                items.forEach(function (r) {
                                        var tr = el('tr');
                                        // v0.16.4 — چک‌باکس برای حذف گروهی بکاپ‌های آپلودی.
                                        var tdChk = el('td');
                                        var chk = document.createElement('input');
                                        chk.type = 'checkbox'; chk.className = 'cfg-bkr-chk'; chk.value = r.file;
                                        tdChk.appendChild(chk);
                                        tr.appendChild(tdChk);
                                        [r.file, r.serial || '—', r.model || '—', r.user || '—', r.created || '—', Math.round(r.size / 1024) + 'KB'].forEach(function (v) {
                                                tr.appendChild(el('td', null, String(v)));
                                        });
                                        var td = el('td');
                                        var dl = el('a', 'cfg-btn', 'دانلود');
                                        dl.href = dlUrl('configrator_download_bundle', { scope: 'remote', file: r.file });
                                        td.appendChild(dl);
                                        var del = el('button', 'cfg-btn cfg-danger', 'حذف');
                                        del.type = 'button';
                                        del.style.marginRight = '6px';
                                        del.addEventListener('click', async function () {
                                                if (!confirm('حذف بکاپ ' + r.file + '؟')) return;
                                                await api('/backups/remote-delete', { file: r.file }, 'POST');
                                                renderRemote();
                                        });
                                        td.appendChild(del);
                                        tr.appendChild(td);
                                        rtb.appendChild(tr);
                                });
                                rt.appendChild(rtb);
                                remoteBox.appendChild(rt);
                                // v0.16.4 — نوار حذف گروهی بکاپ‌های آپلودی.
                                var rbar = el('div'); rbar.style.marginTop = '8px'; rbar.style.display = 'flex'; rbar.style.gap = '6px'; rbar.style.alignItems = 'center';
                                var rSelAll = el('button', 'cfg-btn', 'انتخاب همه');
                                rSelAll.type = 'button';
                                rSelAll.addEventListener('click', function () {
                                        remoteBox.querySelectorAll('.cfg-bkr-chk').forEach(function (c) { c.checked = true; });
                                });
                                var rDelSel = el('button', 'cfg-btn cfg-danger', 'حذف موارد انتخاب‌شده');
                                rDelSel.type = 'button';
                                rDelSel.addEventListener('click', async function () {
                                        var files = [];
                                        remoteBox.querySelectorAll('.cfg-bkr-chk:checked').forEach(function (c) { files.push(c.value); });
                                        if (!files.length) { alert('اول بکاپ‌ها را انتخاب کنید.'); return; }
                                        if (!confirm('حذف ' + files.length + ' بکاپ انتخاب‌شده؟')) return;
                                        await api('/backups/delete-batch', { remote_files: files }, 'POST');
                                        renderRemote();
                                });
                                rbar.appendChild(rSelAll); rbar.appendChild(rDelSel);
                                remoteBox.appendChild(rbar);
                        }).catch(function () {
                                remoteBox.innerHTML = '';
                                remoteBox.appendChild(el('p', 'cfg-hint', 'خطا در خواندن بکاپ‌های آپلودی.'));
                        });
                }
                renderRemote();

                $('#cfg-bk-refresh').addEventListener('click', load);
                load();
        }

        /* ================= صفحه کاربران و کلیدهای API ================= */

        function initUsersPage() {
                if (!$('#cfg-users-page')) return;
                var T = function (k) { return (window.ConfigratorAdminCfg.i18n && window.ConfigratorAdminCfg.i18n[k]) || k; };

                async function loadUsersInto(sel) {
                        var res = await fetch('/wp-json/wp/v2/users?per_page=100', { headers: { 'X-WP-Nonce': C.nonce }, credentials: 'same-origin' });
                        var users = await res.json();
                        sel.innerHTML = '';
                        (users || []).forEach(function (u) {
                                var op = el('option', null, u.name + ' (' + u.slug + ')');
                                op.value = u.id;
                                sel.appendChild(op);
                        });
                }

                async function loadKeys() {
                        var box = $('#cfg-keys-list');
                        var res = await api('/api-keys');
                        box.innerHTML = '';
                        if (!res.keys.length) { box.appendChild(el('p', 'cfg-hint', T('no_data'))); return; }
                        var t = el('table', 'widefat striped');
                        t.innerHTML = '<thead><tr><th>ID</th><th>' + T('select_user') + '</th><th>' + T('key_full') + '</th><th>' + T('key_status') + '</th><th>' + T('key_created_at') + '</th><th>' + T('key_last_used') + '</th><th></th></tr></thead>';
                        var tb = el('tbody');
                        res.keys.forEach(function (k) {
                                var tr = el('tr');
                                // v0.16.4 — ستون کلید کامل: نمایش/پنهان + کپی (درخواست مالک).
                                var tdId = el('td', null, String(k.id));
                                var tdUser = el('td', null, String(k.user_login || k.user_id || '—'));
                                var tdKey = el('td');
                                var hasRaw = k.key_raw && String(k.key_raw).indexOf('cfgk_') === 0;
                                if (hasRaw) {
                                        var wrap = el('div'); wrap.style.display = 'flex'; wrap.style.gap = '6px'; wrap.style.alignItems = 'center';
                                        var inp = el('input', 'cfg-input');
                                        inp.type = 'password'; inp.readOnly = true; inp.value = k.key_raw;
                                        inp.style.direction = 'ltr'; inp.style.fontFamily = 'monospace'; inp.style.minWidth = '300px';
                                        var eye = el('button', 'cfg-btn', T('key_show'));
                                        eye.type = 'button';
                                        eye.addEventListener('click', function () {
                                                var hidden = (inp.type === 'password');
                                                inp.type = hidden ? 'text' : 'password';
                                                eye.textContent = hidden ? T('key_hide') : T('key_show');
                                        });
                                        var cp = makeCopyBtn(inp, T);
                                        wrap.appendChild(inp); wrap.appendChild(eye); wrap.appendChild(cp);
                                        // کد اتصال کامل (API base + کلید) برای کپی یک‌بریه
                                        var codeWrap = el('div'); codeWrap.style.marginTop = '4px';
                                        var codeInp = el('input', 'cfg-input');
                                        codeInp.type = 'password'; codeInp.readOnly = true;
                                        codeInp.value = (window.ConfigratorAdminCfg.api_base || '') + '#' + k.key_raw;
                                        codeInp.style.direction = 'ltr'; codeInp.style.fontFamily = 'monospace'; codeInp.style.minWidth = '300px';
                                        var codeEye = el('button', 'cfg-btn', T('key_show'));
                                        codeEye.type = 'button';
                                        codeEye.addEventListener('click', function () {
                                                var hidden = (codeInp.type === 'password');
                                                codeInp.type = hidden ? 'text' : 'password';
                                                codeEye.textContent = hidden ? T('key_hide') : T('key_show');
                                        });
                                        codeWrap.appendChild(codeInp); codeWrap.appendChild(codeEye); codeWrap.appendChild(makeCopyBtn(codeInp, T));
                                        tdKey.appendChild(wrap);
                                        tdKey.appendChild(codeWrap);
                                } else {
                                        // کلیدهای قدیمی: فقط هش ذخیره شده بود — قابل نمایش نیستند.
                                        tdKey.appendChild(el('span', 'cfg-hint', k.key_prefix + ' — ' + T('key_legacy_hint')));
                                }
                                tr.appendChild(tdId); tr.appendChild(tdUser); tr.appendChild(tdKey);
                                tr.appendChild(el('td', null, String(k.status || '—')));
                                tr.appendChild(el('td', null, String(k.created_at || '—')));
                                tr.appendChild(el('td', null, (k.last_used_at || '—') + (k.last_ip ? ' @' + k.last_ip : '')));
                                var td = el('td');
                                if (k.status === 'active') {
                                        var rv = el('button', 'cfg-btn', T('revoke'));
                                        rv.type = 'button';
                                        rv.addEventListener('click', async function () { await api('/api-keys/' + k.id + '?revoke=1', null, 'DELETE'); loadKeys(); });
                                        td.appendChild(rv);
                                }
                                var del = el('button', 'cfg-btn cfg-danger', T('delete'));
                                del.type = 'button'; del.style.marginRight = '6px';
                                del.addEventListener('click', async function () { if (!confirm(T('confirm_delete'))) return; await api('/api-keys/' + k.id, null, 'DELETE'); loadKeys(); });
                                td.appendChild(del);
                                tr.appendChild(td);
                                tb.appendChild(tr);
                        });
                        t.appendChild(tb);
                        box.appendChild(t);
                }

                $('#cfg-key-create').addEventListener('click', async function () {
                        var uid = Number($('#cfg-key-user').value || 0);
                        if (!uid) { alert(T('select_user')); return; }
                        var res = await api('/api-keys', { user_id: uid, note: $('#cfg-key-note').value }, 'POST');
                        var box = $('#cfg-key-new');
                        box.classList.remove('cfg-hidden');
                        box.innerHTML = '';
                        box.appendChild(el('strong', null, T('key_created')));
                        var inp = el('input', 'cfg-input');
                        inp.type = 'text'; inp.readOnly = true; inp.value = res.created.key;
                        inp.style.direction = 'ltr'; inp.style.width = '100%'; inp.style.marginTop = '6px';
                        box.appendChild(inp);
                        var krow = el('div'); krow.style.display = 'flex'; krow.style.gap = '6px'; krow.style.alignItems = 'center';
                        krow.appendChild(inp);
                        krow.appendChild(makeCopyBtn(inp, T));
                        box.appendChild(krow);
                        // کد اتصال ترکیبی = آدرس API + کلید (مثل محتوای QR ولی متنی)
                        var h = el('strong', null, T('connection_code'));
                        h.style.marginTop = '10px'; h.style.display = 'block';
                        box.appendChild(h);
                        box.appendChild(el('span', 'cfg-hint', T('connection_code_hint')));
                        var inp2 = el('input', 'cfg-input');
                        inp2.type = 'text'; inp2.readOnly = true; inp2.value = res.created.connection_code || (res.created.key);
                        inp2.style.direction = 'ltr'; inp2.style.width = '100%'; inp2.style.marginTop = '4px';
                        var crow = el('div'); crow.style.display = 'flex'; crow.style.gap = '6px'; crow.style.alignItems = 'center';
                        crow.appendChild(inp2);
                        crow.appendChild(makeCopyBtn(inp2, T));
                        box.appendChild(crow);
                        inp2.select();
                        loadKeys();
                });

                var apiBaseInput = $('#cfg-api-base');
                if (apiBaseInput) {
                        $('#cfg-api-base-copy').addEventListener('click', function () { copyText(apiBaseInput, T); });
                }

                async function loadUserProfiles() {
                        var uid = Number($('#cfg-up-user').value || 0);
                        var box = $('#cfg-up-list');
                        box.innerHTML = '';
                        if (!uid) return;
                        var res = await api('/user-profiles?user_id=' + uid);
                        if (!res.profiles.length) { box.appendChild(el('p', 'cfg-hint', T('no_data'))); return; }
                        var modelsRes = await api('/models');
                        var modelName = {};
                        (modelsRes.models || []).forEach(function (m) { modelName[m.id] = m.display_name; });
                        var t = el('table', 'widefat striped');
                        t.innerHTML = '<thead><tr><th>ID</th><th>' + T('menu_models') + '</th><th>' + T('profile_name') + '</th><th>پیش‌فرض</th><th></th></tr></thead>';
                        var tb = el('tbody');
                        res.profiles.forEach(function (p) {
                                var tr = el('tr');
                                [p.id, modelName[p.model_id] || p.model_id, p.name, p.is_default ? '✓' : '—'].forEach(function (v) {
                                        tr.appendChild(el('td', null, String(v)));
                                });
                                var td = el('td');
                                var del = el('button', 'cfg-btn cfg-danger', T('delete'));
                                del.type = 'button';
                                del.addEventListener('click', async function () { if (!confirm(T('confirm_delete'))) return; await api('/user-profiles/' + p.id, null, 'DELETE'); loadUserProfiles(); });
                                td.appendChild(del);
                                tr.appendChild(td);
                                tb.appendChild(tr);
                        });
                        t.appendChild(tb);
                        box.appendChild(t);
                }

                $('#cfg-up-user').addEventListener('change', loadUserProfiles);

                $('#cfg-up-new').addEventListener('click', async function () {
                        var uid = Number($('#cfg-up-user').value || 0);
                        if (!uid) { alert(T('select_user')); return; }
                        var editor = $('#cfg-up-editor');
                        editor.innerHTML = '';
                        var modelsRes = await api('/models');
                        var models = modelsRes.models || [];
                        if (!models.length) { alert(T('no_data')); return; }
                        var card = el('div', 'cfg-card');
                        var row1 = el('div', 'cfg-row');
                        row1.appendChild(el('label', null, T('menu_models') + ':'));
                        var mSel = el('select', 'cfg-input');
                        models.forEach(function (m) { var op = el('option', null, m.display_name); op.value = m.id; mSel.appendChild(op); });
                        row1.appendChild(mSel);
                        row1.appendChild(el('label', null, T('profile_name') + ':'));
                        var nInp = el('input', 'cfg-input'); nInp.type = 'text';
                        row1.appendChild(nInp);
                        var defL = el('label'); var defC = el('input'); defC.type = 'checkbox'; defC.value = '1';
                        defL.appendChild(defC); defL.appendChild(el('span', null, ' ' + T('profile_select') + ' پیش‌فرض'));
                        row1.appendChild(defL);
                        card.appendChild(row1);

                        var formBox = el('div');
                        card.appendChild(formBox);

                        function renderForm(model) {
                                formBox.innerHTML = '';
                                var schema = model.schema_json ? JSON.parse(model.schema_json) : null;
                                if (!schema || !schema.groups) { formBox.appendChild(el('p', 'cfg-err', 'schema?')); return; }
                                schema.groups.forEach(function (g) {
                                        var gEl = el('div', 'cfg-group');
                                        gEl.appendChild(el('strong', null, g.title));
                                        (g.fields || []).forEach(function (f) {
                                                var row = el('div', 'cfg-field-row');
                                                row.appendChild(el('label', null, f.label));
                                                var inp = fieldInput(f, undefined);
                                                inp.dataset.groupId = g.id;
                                                row.appendChild(inp);
                                                if (f.hint) row.appendChild(el('span', 'cfg-hint', f.hint));
                                                gEl.appendChild(row);
                                        });
                                        formBox.appendChild(gEl);
                                });
                        }
                        var current = models[0];
                        renderForm(current);
                        mSel.addEventListener('change', function () {
                                current = models.find(function (m) { return Number(m.id) === Number(mSel.value); });
                                renderForm(current);
                        });

                        var actions = el('div', 'cfg-row');
                        var save = el('button', 'cfg-btn cfg-primary', T('save'));
                        save.type = 'button';
                        var cancel = el('button', 'cfg-btn', T('cancel'));
                        cancel.type = 'button';
                        actions.appendChild(save); actions.appendChild(cancel);
                        card.appendChild(actions);
                        cancel.addEventListener('click', function () { editor.classList.add('cfg-hidden'); });
                        save.addEventListener('click', async function () {
                                var name = nInp.value.trim();
                                if (!name) { alert(T('profile_name')); return; }
                                var data = {};
                                editor.querySelectorAll('[data-field-id]').forEach(function (inp) {
                                        var gid = inp.dataset.groupId, fid = inp.dataset.fieldId;
                                        data[gid + '.' + fid] = ('checkbox' === inp.type) ? (inp.checked ? '1' : '0') : inp.value;
                                });
                                await api('/user-profiles', { user_id: uid, model_id: current.id, name: name, is_default: defC.checked ? 1 : 0, data: data }, 'POST');
                                editor.classList.add('cfg-hidden');
                                loadUserProfiles();
                        });

                        editor.appendChild(card);
                        editor.classList.remove('cfg-hidden');
                });

                loadUsersInto($('#cfg-key-user')).then(loadKeys);
                loadUsersInto($('#cfg-up-user')).then(loadUserProfiles);
        }

        document.addEventListener('DOMContentLoaded', function () {
                initModelsPage();
                initProfilesPage();
                initLogsPage();
                initBackupsPage();
                initUsersPage();
        });
})();
