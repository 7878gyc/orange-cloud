// Cloudflare Worker：把 Cloudflare OAuth 的 https 回调 302 回 App 自定义 scheme。
// 部署后在 OAUTH_REDIRECT_URI 和 OAuth Client 的 Redirect URL 里填 Worker 的 https 地址。
// 不保存 code，不换 token；PKCE 和 state 校验都在 App 端完成。
export default {
  async fetch(request) {
    const url = new URL(request.url);
    const app = new URL("orangecloud://oauth/callback");
    const error = url.searchParams.get("error");
    if (error) {
      app.searchParams.set("error", url.searchParams.get("error_description") || error);
      return Response.redirect(app.toString(), 302);
    }
    const code = url.searchParams.get("code");
    const state = url.searchParams.get("state");
    if (!code || !state) {
      app.searchParams.set("error", "invalid_response");
      return Response.redirect(app.toString(), 302);
    }
    app.searchParams.set("code", code);
    app.searchParams.set("state", state);
    return Response.redirect(app.toString(), 302);
  },
};
