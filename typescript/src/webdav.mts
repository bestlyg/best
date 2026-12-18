// Local macOS WebDAV mount. Linux guests never load this module.
import { createServer as httpServer } from "node:http";
import * as fs from "node:fs";
import { randomBytes } from "node:crypto";
import { once } from "node:events";
import { basename } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
const asyncExec = promisify(execFile);
const MiB = 1 << 20;
export async function webdav(
  path: string,
  chunk: number,
  callback: (op: string, args: object) => Promise<any>,
  relative: (path: string) => string,
  check: (ok: unknown) => asserts ok,
  signal: AbortSignal,
) {
  const prefix = "/" + randomBytes(32).toString("hex"),
    cookie = "bs=" + randomBytes(32).toString("hex"),
    date = new Date().toUTCString();
  let mounted = false,
    issued = false,
    host = "";
  const server = httpServer(async (req, res) => {
    const headers = (code: number, n = 0, extra: Record<string, string> = {}) =>
      res.writeHead(code, {
        Connection: "close",
        DAV: "1",
        Allow: "OPTIONS, PROPFIND, HEAD, GET",
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "Last-Modified": date,
        "Content-Length": n,
        ...extra,
      });
    try {
      const url = req.url ?? "",
        depth = req.headers.depth ?? "0";
      if (
        req.headers.host !== host ||
        !url.startsWith(prefix + "/") ||
        /%2f/i.test(url)
      )
        return headers(404).end();
      const rel = decodeURIComponent(
        url.slice(prefix.length + 1).replace(/\/$/, ""),
      );
      if (rel) relative(rel);
      if (req.method === "OPTIONS" && !rel && !issued && !mounted) {
        issued = true;
        return headers(200, 0, {
          "Set-Cookie": cookie + "; Path=" + prefix + "/",
        }).end();
      }
      if (req.headers.cookie !== cookie || (!mounted && (rel || depth !== "0")))
        return headers(403).end();
      if (req.method === "OPTIONS") return headers(200).end();
      if (!["PROPFIND", "GET", "HEAD"].includes(req.method!))
        return headers(405).end();
      let received = 0;
      for await (const data of req) {
        received += data.length;
        check(received <= 65536);
      }
      const call = (method: string, extra: object = {}) =>
        callback("volume", {
          method,
          path: "/" + basename(path) + "/" + rel,
          ...extra,
        });
      const info = rel ? await call("stat") : { dir: true };
      const size = info.size;
      if (req.method === "PROPFIND") {
        if (depth !== "0" && depth !== "1") return headers(403).end();
        let xml =
          '<?xml version="1.0" encoding="utf-8"?><D:multistatus xmlns:D="DAV:">';
        let bytes = 0;
        function prop(p: string, directory: boolean, n?: number) {
          const href =
            prefix +
            "/" +
            p.split("/").map(encodeURIComponent).join("/") +
            (directory && p ? "/" : "");
          const name = basename(p)
            .replaceAll("&", "&amp;")
            .replaceAll("<", "&lt;")
            .replaceAll(">", "&gt;");
          const kind = directory ? "<D:collection/>" : "";
          const len =
            n === undefined
              ? ""
              : "<D:getcontentlength>" + n + "</D:getcontentlength>";
          const line =
            "<D:response><D:href>" +
            href +
            "</D:href><D:propstat><D:prop><D:displayname>" +
            name +
            "</D:displayname><D:resourcetype>" +
            kind +
            "</D:resourcetype>" +
            len +
            "<D:getlastmodified>" +
            date +
            "</D:getlastmodified></D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>";
          bytes += Buffer.byteLength(line);
          check(bytes < 4 * MiB);
          xml += line;
        }
        prop(rel, info.dir, size);
        if (depth === "1" && info.dir) {
          let offset: number | null = 0;
          while (offset !== null) {
            const page = await call("list", { offset, details: true });
            for (const item of page.entries)
              prop(
                (rel ? rel + "/" : "") + item.name,
                item.type === "directory",
                item.size,
              );
            offset = page.next;
          }
        }
        xml += "</D:multistatus>";
        return headers(207, Buffer.byteLength(xml), {
          "Content-Type": "text/xml; charset=utf-8",
        }).end(xml);
      }
      if (req.method === "HEAD") return headers(200, size ?? 0).end();
      if (info.dir) return headers(405).end();
      let start = 0,
        end = size;
      if (req.headers.range) {
        const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range);
        if (!range) return headers(416).end();
        const [, a, b] = range;
        start = a ? Number(a) : Math.max(0, size - Number(b));
        if (a && b) end = Math.min(size, Number(b) + 1);
        if (start >= end) return headers(416).end();
        headers(206, end - start, {
          "Content-Range": "bytes " + start + "-" + (end - 1) + "/" + size,
        });
      } else headers(200, size);
      while (start < end && !res.destroyed) {
        const length = Math.min(chunk, end - start);
        const data = Buffer.from(
          await call("read", { offset: start, length }),
          "base64",
        );
        check(data.length && data.length <= length);
        if (!res.write(data)) await once(res, "drain", { signal });
        start += data.length;
      }
      res.end();
    } catch {
      if (res.headersSent) res.destroy();
      else headers(404).end();
    }
  });
  server.maxConnections = 8;
  server.setTimeout(10000);
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const addr = server.address();
  check(addr && typeof addr !== "string");
  host = "127.0.0.1:" + addr.port;
  const device = fs.statSync(path).dev;
  async function close() {
    try {
      if (mounted || fs.statSync(path).dev !== device)
        await asyncExec("/sbin/umount", ["-f", path], { timeout: 5000 });
    } finally {
      server.close();
      server.closeAllConnections();
    }
  }
  try {
    await asyncExec(
      "/sbin/mount_webdav",
      [
        "-S",
        "-o",
        "rdonly,nosuid,nodev,noexec,nobrowse",
        "http://" + host + prefix + "/",
        path,
      ],
      { env: { NO_PROXY: "127.0.0.1" }, timeout: 8000, signal },
    );
    mounted = true;
    return close;
  } catch (e) {
    await close();
    throw e;
  }
}
