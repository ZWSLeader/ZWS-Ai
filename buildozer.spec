[app]
title = ZWS Ai
package.name=zws_ai
package.domain = com.zwsai
source.dir = .
source.include_exts = py,png,jpg,kv,json
version = 0.3.0
requirements = python3,kivy,certifi,openssl
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #130B2B
android.permissions = INTERNET
android.api = 35
android.minapi = 24
android.archs = arm64-v8a
p4a.branch = develop
