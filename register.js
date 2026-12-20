const dialog = document.querySelector("#account");
const trigger = document.querySelector("#register");
const form = document.querySelector("#signup");
const result = document.querySelector("#registered");
const phone = document.querySelector("#phone");
const password = document.querySelector("#password");
const confirmation = document.querySelector("#confirm-password");
const submit = form.querySelector("button");
const error = document.querySelector("#signup-error");
const marker = "warmPaw.registered";
let registered = false;
try {
  registered = localStorage.getItem(marker) === "yes";
} catch {
  // Private browsing may disable storage.
}
if (registered) trigger.textContent = "已注册";

function showPanel(success) {
  form.hidden = success;
  result.hidden = !success;
  document.querySelector("#account-title").textContent = success ? "注册成功" : "注册暖爪账号";
  (success ? document.querySelector("#finish") : phone).focus();
}

function clearError() {
  error.textContent = "";
  for (const input of form.querySelectorAll("[aria-invalid]")) {
    input.removeAttribute("aria-invalid");
    input.removeAttribute("aria-errormessage");
  }
}

function fail(message, input) {
  error.textContent = message;
  if (input) {
    input.setAttribute("aria-invalid", "true");
    input.setAttribute("aria-errormessage", error.id);
    input.focus();
  }
}

trigger.onclick = () => {
  dialog.showModal();
  showPanel(registered);
};
document.querySelector("#another").onclick = () => showPanel(false);
function closeAccount() {
  form.reset();
  clearError();
  dialog.close();
  trigger.focus();
}

document.querySelector("#finish").onclick = closeAccount;
document.querySelector("#dismiss").onclick = closeAccount;
dialog.oncancel = (event) => {
  event.preventDefault();
  closeAccount();
};
form.oninput = clearError;

form.onsubmit = async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  clearError();
  const number = phone.value.trim();
  if (!/^1[3-9][0-9]{9}$/.test(number)) return fail("请输入有效的 11 位手机号", phone);
  const length = Array.from(password.value).length;
  if (length < 8 || length > 128 || !password.value.trim()) {
    return fail("请输入 8 至 128 位密码，不能全为空格", password);
  }
  if (confirmation.value !== password.value) return fail("两次输入的密码不一致", confirmation);

  submit.disabled = true;
  submit.textContent = "注册中…";
  for (const input of form.querySelectorAll("input")) input.readOnly = true;
  try {
    const response = await fetch("/api/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone: number, password: password.value }),
      signal: AbortSignal.timeout(10000),
    });
    const data = await response.json();
    if (response.status !== 201) {
      if (dialog.open) fail(data.message || "注册失败，请稍后再试", response.status === 409 ? phone : null);
      return;
    }
    form.reset();
    registered = true;
    trigger.textContent = "已注册";
    try {
      localStorage.setItem(marker, "yes");
    } catch {
      // The account is saved even when this browser cannot remember the status.
    }
    if (dialog.open) showPanel(true);
  } catch {
    if (dialog.open) fail("无法确认注册结果，请检查本地服务后重试");
  } finally {
    submit.disabled = false;
    submit.textContent = "立即注册";
    for (const input of form.querySelectorAll("input")) input.readOnly = false;
  }
};
