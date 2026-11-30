# Nginx 配置讲解

本文围绕下面这份 Nginx 配置，依次说明它的整体作用、各配置块的含义、请求的匹配过程，以及静态文件、错误页、API 反向代理和 SSE 长连接的处理方式。

## 一、原始配置

```nginx
#user  nobody;
worker_processes  1;

#error_log  logs/error.log;
#error_log  logs/error.log  notice;
#error_log  logs/error.log  info;

#pid        logs/nginx.pid;


events {
    worker_connections  1024;
}


http {
    include       mime.types;
    default_type  application/octet-stream;

    #access_log  logs/access.log  main;

    sendfile        on;
    #tcp_nopush     on;

    #keepalive_timeout  0;
    keepalive_timeout  65;

    #gzip  on;

    server {
        listen       80;
        server_name  localhost;

        location / {
            root   html/public;
            index  index.html index.htm;
        }

        error_page   500 502 503 504  /50x.html;
        location = /50x.html {
            root   html;
        }

        location /api/ {
            proxy_pass http://localhost:8000;
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # SSE support
            proxy_buffering off;
            proxy_cache off;
            proxy_read_timeout 300s;
        }
    }
}
```

## 二、整体作用

这份配置搭起了一个完整的前后端访问入口：

- Nginx 在 80 端口接收 HTTP 请求。
- 普通请求由 `html/public` 目录中的静态文件处理。
- 以 `/api/` 开头的请求转发到本机 `8000` 端口上的后端服务。
- API 代理为 SSE 长连接关闭了响应缓冲，并延长了读取超时时间。
- 出现 500、502、503、504 时，可以返回 `html/50x.html`。

请求的整体走向可以概括为：

```text
浏览器
  ├─ /api/...  → http://localhost:8000/api/...
  ├─ /50x.html → html/50x.html
  └─ 其他路径  → html/public/...
```

> `#` 开头的内容是注释，不会生效。例如 `#user nobody;`、`#worker_processes 1;` 只是保留在文件中的配置示例。

## 三、Nginx 配置的层级

这份配置包含以下几层：

```text
主配置
├─ worker_processes：worker 进程数量
├─ events：网络连接处理
└─ http：HTTP 服务
   └─ server：一个虚拟主机
      └─ location：根据 URL 路径选择处理方式
```

- 主配置控制 Nginx 本身的运行方式。
- `events` 控制连接处理能力。
- `http` 存放 HTTP 服务的公共配置。
- `server` 表示监听某个端口和主机名的站点。
- `location` 根据请求路径决定使用静态文件还是反向代理。

## 四、主配置与 events

```nginx
#user  nobody;
worker_processes  1;
```

### `user nobody;`

这一行被注释了，因此没有实际生效。

如果启用，常见作用是让 Nginx 的 worker 子进程以低权限用户 `nobody` 运行。Nginx 主进程通常先以较高权限启动并绑定 80 端口，然后由 worker 进程处理实际请求，从而降低 worker 进程拥有过高权限的风险。

### `worker_processes 1;`

这一行也被注释了，因此实际使用 Nginx 的默认配置。Nginx 的常见默认值是 1 个 worker 进程。生产环境经常配置为：

```nginx
worker_processes auto;
```

由 Nginx 根据 CPU 核数决定 worker 数量。

```nginx
events {
    worker_connections  1024;
}
```

`events` 块用于配置连接处理。

`worker_connections 1024` 表示每个 worker 进程最多维护约 1024 个连接。浏览器使用 HTTP keep-alive 时会复用连接，因此这不直接等于每秒能够处理 1024 个请求。反向代理场景中，Nginx 与后端之间的连接也会消耗连接资源。

## 五、http 公共配置

```nginx
http {
    include       mime.types;
    default_type  application/octet-stream;
```

`http` 块用于定义 HTTP 服务。

### `include mime.types;`

加载 MIME 类型映射表。例如：

- `.html` 返回 `text/html`
- `.css` 返回 `text/css`
- `.js` 返回 JavaScript 对应的 MIME 类型
- `.png` 返回 `image/png`

正确的 MIME 类型能够帮助浏览器判断如何展示文件。

### `default_type application/octet-stream;`

如果服务器无法根据文件扩展名识别类型，就使用 `application/octet-stream`。浏览器通常会把这种响应作为二进制文件下载。

### 访问日志和 sendfile

```nginx
#access_log  logs/access.log  main;

sendfile        on;
```

`access_log` 被注释，因此这份配置没有显式启用访问日志。

`sendfile on;` 启用操作系统提供的 sendfile 机制。Nginx 发送静态文件时可以避免在用户态和内核态之间重复复制数据，从而提高静态文件的发送效率。

### keep-alive

```nginx
keepalive_timeout  65;
```

客户端连接空闲后最多保持 65 秒。在此期间，浏览器可以继续复用同一条连接发送请求。

`#tcp_nopush on;` 和 `#gzip on;` 都被注释，因此这里没有启用 tcp_nopush 或 Nginx 的 gzip 压缩。

## 六、server 与请求入口

```nginx
server {
    listen       80;
    server_name  localhost;
}
```

这两行分别处理两件不同的事情：

```text
listen       负责“在哪个地址和端口接收连接”
server_name  负责“连接建立后，请求应该交给哪个站点”
```

### `listen 80;`

表示 Nginx 监听本机的 80 端口，也就是 HTTP 的默认端口。

浏览器访问：

```text
http://localhost
```

等价于：

```text
http://localhost:80
```

只写 `listen 80;` 时，Nginx 通常会监听本机的所有 IPv4 地址，近似于：

```text
0.0.0.0:80
```

因此只要防火墙允许，通过本机局域网 IP 也可能访问该站点。

如果只允许本机访问，可以指定回环地址：

```nginx
listen 127.0.0.1:80;
```

如果只监听某个指定网卡：

```nginx
listen 192.168.1.100:80;
```

在 Linux 等系统中，80 属于特权端口。Nginx 主进程通常需要以 root 身份启动，或者授予绑定低编号端口的能力。

### `server_name localhost;`

浏览器访问：

```text
http://localhost/index.html
```

时，除了连接到 80 端口，还会发送类似下面的请求头：

```http
Host: localhost
```

Nginx 收到连接后，会把请求头中的主机名与各 `server` 块的 `server_name` 进行匹配。

例如有两个站点：

```nginx
server {
    listen 80;
    server_name localhost;

    # localhost 的站点配置
}

server {
    listen 80;
    server_name example.com;

    # example.com 的站点配置
}
```

- 请求 `http://localhost` 时，选择第一个站点。
- 请求 `http://example.com` 时，选择第二个站点。

### `server_name` 不是访问控制

虽然配置了 `server_name localhost;`，但这不代表只能通过 `localhost` 访问。

当前配置只有一个监听 80 端口的 `server` 块。当没有其他主机名匹配项时，Nginx 会使用这个 `server` 作为默认站点。因此，用 `127.0.0.1` 或本机局域网 IP 访问时，请求也可能仍然进入该站点。

真正限制可以从哪些地址访问的是 `listen`。`server_name` 只是虚拟主机匹配规则。

## 七、静态文件服务

```nginx
location / {
    root   html/public;
    index  index.html index.htm;
}
```

`location /` 是默认路径规则，通常匹配没有被更具体规则命中的请求。

### `root html/public;`

指定静态文件的根目录。文件路径由“根目录 + 请求 URI”组成。例如访问：

```text
/index.html
/assets/app.css
/images/logo.png
```

会分别对应：

```text
html/public/index.html
html/public/assets/app.css
html/public/images/logo.png
```

这里的 `html/public` 是相对路径，通常相对于 Nginx 的前缀目录或安装目录，而不是相对于配置文件中刚好看到的当前命令行目录。

### `index index.html index.htm;`

访问以 `/` 结尾的路径时，Nginx 按顺序尝试目录索引文件：

1. `index.html`
2. `index.htm`

访问 `/` 时，通常会返回 `html/public/index.html`。

## 八、错误页

```nginx
error_page   500 502 503 504  /50x.html;
location = /50x.html {
    root   html;
}
```

出现 500、502、503、504 状态码时，Nginx 内部跳转到 `/50x.html`。

精确匹配的 `location = /50x.html` 使用根目录 `html`，因此实际文件是：

```text
html/50x.html
```

这是 Nginx 的内部重定向，浏览器地址栏中的 URL 通常会保持原请求地址不变。

### 关于后端错误页

默认情况下，Nginx 可能直接透传后端返回的 500、502、503、504 响应，不进入本地错误页。如果希望后端主动返回的这些状态码也统一显示 `50x.html`，可以增加：

```nginx
proxy_intercept_errors on;
```

Nginx 自身因为没有连接上后端或等待后端超时而生成的 502、504，通常仍会使用错误页。

## 九、API 反向代理

```nginx
location /api/ {
    proxy_pass http://localhost:8000;
}
```

所有以 `/api/` 开头的请求都会转发给本机 8000 端口的后端服务。

### `proxy_pass` 不会去掉 /api

当前 `proxy_pass` 只写了协议、主机和端口，没有附加 URI 路径：

```nginx
proxy_pass http://localhost:8000;
```

因此 Nginx 会把原始请求 URI 原样追加到后端地址上：

| 客户端请求 | 后端收到的请求 |
| --- | --- |
| `/api/users` | `/api/users` |
| `/api/v1/chat` | `/api/v1/chat` |
| `/api/` | `/api/` |

如果后端接口本身不带 `/api` 前缀，希望 Nginx 去掉这个前缀，可以在 `proxy_pass` 后增加 `/`：

```nginx
proxy_pass http://localhost:8000/;
```

这时的转发结果为：

| 客户端请求 | 后端收到的请求 |
| --- | --- |
| `/api/users` | `/users` |
| `/api/v1/chat` | `/v1/chat` |

原因是匹配到的 `/api/` 被替换成了 `proxy_pass` 中的 `/`。

### `/api` 不会匹配 `/api/`

`location /api/` 匹配的是带有末尾斜杠的路径。请求 `/api` 本身通常不会进入这个代理规则，而会退回 `location /`，于是 Nginx 尝试寻找名为 `api` 的静态文件；文件通常不存在，因此一般返回 404。

如果需要兼容 `/api`，可以增加一个精确匹配并跳转：

```nginx
location = /api {
    return 301 /api/;
}
```

## 十、代理请求头

```nginx
proxy_http_version 1.1;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

### `proxy_http_version 1.1;`

Nginx 使用 HTTP/1.1 与后端通信。SSE、长连接以及后端连接复用等功能通常需要 HTTP/1.1。

### `proxy_set_header Host $host;`

把客户端请求中的主机名传给后端。例如客户端访问 `localhost`，后端收到的 `Host` 也会基于 `localhost`。

### `proxy_set_header X-Real-IP $remote_addr;`

把与 Nginx 直接建立连接的客户端 IP 传给后端。后端如果只看到 `127.0.0.1`，通常会从这个请求头中读取真实客户端地址。

### `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`

把客户端 IP 添加到 `X-Forwarded-For` 代理链中。如果请求已经带有 `X-Forwarded-For`，Nginx 会保留原内容并追加当前客户端 IP。

### `proxy_set_header X-Forwarded-Proto $scheme;`

告诉后端原始请求使用的协议。当前只监听 HTTP，所以通常是 `http`。如果以后由 Nginx 配置 HTTPS，这里通常会变成 `https`。

## 十一、SSE 相关配置

```nginx
proxy_buffering off;
proxy_cache off;
proxy_read_timeout 300s;
```

SSE（Server-Sent Events）是一种服务器持续向浏览器推送文本事件的连接，例如流式对话、实时通知和进度输出。

### `proxy_buffering off;`

关闭代理响应缓冲。后端产生数据后，Nginx 会尽快把数据转发给浏览器，而不是先积攒在缓冲区中。流式输出依赖这个行为。

### `proxy_cache off;`

明确关闭代理缓存，避免把 API 或流式响应缓存下来。

### `proxy_read_timeout 300s;`

与后端成功建立连接后，如果连续 300 秒都没有从后端读到数据，就认为读取超时。

这个参数限制的是“两次成功读取之间”的等待时间，不是整个 SSE 连接最多只能存在 300 秒。只要后端定期发送数据或心跳，连接就可以继续维持。

如果后端可能在较长一段时间内完全没有输出，建议在 SSE 响应中定期发送心跳事件，或者根据业务情况进一步调整超时时间。

在实际项目中，还可以让后端返回：

```http
X-Accel-Buffering: no
```

明确要求 Nginx 不要缓冲该响应。

## 十二、常见请求示例

假设 Nginx 实际安装目录下存在对应的文件：

| 请求 | 处理方式 | 实际目标或结果 |
| --- | --- | --- |
| `/` | 静态文件 | `html/public/index.html` |
| `/favicon.ico` | 静态文件 | `html/public/favicon.ico` |
| `/assets/app.js` | 静态文件 | `html/public/assets/app.js` |
| `/api/users` | 反向代理 | `http://localhost:8000/api/users` |
| `/api/stream` | 反向代理并支持 SSE | `http://localhost:8000/api/stream` |
| `/50x.html` | 错误页文件 | `html/50x.html` |
| `/api` | 默认静态路径 | 通常因静态文件不存在而返回 404 |

## 十三、配置中值得注意的地方

### 1. 80 端口默认对所有 IPv4 地址开放

`listen 80;` 不等于只允许 `localhost` 访问。如果只想提供本机访问，应使用：

```nginx
listen 127.0.0.1:80;
```

### 2. `server_name` 不是安全边界

当前只有一个 `server` 块，它会成为 80 端口的默认站点。不要依赖 `server_name localhost` 来阻止其他主机名或 IP 访问。

### 3. 确认后端是否需要 `/api` 前缀

保持下面这种写法时，后端收到 `/api/...`：

```nginx
proxy_pass http://localhost:8000;
```

使用下面这种写法时，Nginx 会去掉 `/api/`：

```nginx
proxy_pass http://localhost:8000/;
```

应根据后端的实际接口路径选择。

### 4. 考虑兼容不带末尾斜杠的 `/api`

如果 `/api` 也需要进入 API 代理，可以增加：

```nginx
location = /api {
    return 301 /api/;
}
```

### 5. SSE 超时不是连接总寿命

`proxy_read_timeout 300s` 计算的是连续空闲时间。长连接需要后端定期输出数据或发送心跳。

### 6. 统一后端错误页时需要拦截代理错误

如果希望后端返回的 500 等错误也显示本地 `50x.html`，需要开启：

```nginx
proxy_intercept_errors on;
```

### 7. 静态目录是相对路径

`root html/public;` 和 `root html;` 通常相对于 Nginx 的前缀目录或安装目录。修改 Nginx 的启动目录或安装结构后，应确认这些路径仍然指向实际文件。

## 十四、总结

这份配置的核心职责是：

1. 在 80 端口接收 HTTP 请求。
2. 将普通请求交给 `html/public` 中的静态文件处理。
3. 将 `/api/` 请求原样转发给 `localhost:8000`。
4. 为 SSE 关闭代理缓冲，并设置 300 秒无数据读取超时。
5. 为部分服务端错误提供统一的 50x 页面。

最重要的理解是：`listen` 决定 Nginx 在哪里接收连接，`server_name` 决定连接建立后匹配哪个站点；`location` 再根据 URL 路径决定请求交给静态文件还是后端服务。
