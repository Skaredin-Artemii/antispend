export const ADMIN_SESSION_COOKIE = "antispend_admin_session";

export function setAdminSessionCookie(token: string | null) {
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  const value = token ? encodeURIComponent(token) : "";
  const expires = token ? "" : "; Max-Age=0";
  document.cookie = `${ADMIN_SESSION_COOKIE}=${value}; Path=/admin; SameSite=Strict${secure}${expires}`;
}
