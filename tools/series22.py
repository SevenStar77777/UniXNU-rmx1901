import base64, pathlib

B64 = "ZGlmZiAtLWdpdCBhL2JzZC9rZXJuL2RlY21wZnMuYyBiL2JzZC9rZXJuL2RlY21wZnMuYwppbmRleCAyYTkzNjAxLi4wYjdiYWZhIDEwMDY0NAotLS0gYS9ic2Qva2Vybi9kZWNtcGZzLmMKKysrIGIvYnNkL2tlcm4vZGVjbXBmcy5jCkBAIC0xMTM4LDcgKzExMzgsNyBAQCByZWdpc3Rlcl9kZWNtcGZzX2RlY29tcHJlc3Nvcih1aW50MzJfdCBjb21wcmVzc2lvbl90eXBlLCBjb25zdCBkZWNtcGZzX3JlZ2lzdHJhdAogCiAJLyogbWFrZSBzdXJlIHRoZSByZWdpc3RyYXRpb24gZm9yIHRoaXMgdHlwZSBpcyB6ZXJvICovCiAJaWYgKGRlY29tcHJlc3NvcnNbY29tcHJlc3Npb25fdHlwZV0gIT0gTlVMTCkgewotCQlyZXQgPSBFRVhJU1Q7CisJCXJldCA9IDA7CiAJCWdvdG8gb3V0OwogCX0KIAlkZWNvbXByZXNzb3JzW2NvbXByZXNzaW9uX3R5cGVdID0gcmVnaXN0cmF0aW9uOwpAQCAtMTIwMSw4ICsxMjAxLDcgQEAgcm14MTkwMV9kZWNtcGZzX292ZXJyaWRlX3R5cGU0KHZvaWQpCiAJbGNrX3J3X2xvY2tfZXhjbHVzaXZlKCZkZWNvbXByZXNzb3JzTG9jayk7CiAJZGVjb21wcmVzc29yc1s0IC8qIENNUF9UeXBlNDogemxpYiBzdHJlYW0gaW4gdGhlIHJlc291cmNlIGZvcmsgKi9dID0gcmVnOwogCWxja19yd191bmxvY2tfZXhjbHVzaXZlKCZkZWNvbXByZXNzb3JzTG9jayk7Ci0JSU9TZXJ2aWNlUHVibGlzaFJlc291cmNlKCJjb20uYXBwbGUuQXBwbGVGU0NvbXByZXNzaW9uLlR5cGU0IiwgVFJVRSk7Ci0JcHJpbnRmKCJbcm14MTkwMS16bGliXSB0eXBlNCBkZWNvbXByZXNzb3IgaW5zdGFsbGVkIChybXhaMSlcbiIpOworCXByaW50ZigiW3JteDE5MDEtemxpYl0gdHlwZTQgZGVjb21wcmVzc29yIGluc3RhbGxlZCAocm14WjFxMjIpXG4iKTsKIH0KIAogc3RhdGljIGludAo="

p = pathlib.Path("patches/xnu/zzzzzzzzzzzzzzzzzz-rmx1901-decmpfs-quiet.patch")
p.write_bytes(base64.b64decode(B64))
print("patch bytes", p.stat().st_size)

series = pathlib.Path("patches/xnu/series")
s = series.read_text()
line = p.name
if line not in s:
    s = s.rstrip("\n") + "\n"
    s += "# chain22: the prelinked AppleFSCompression kext re-registers type 4 on every\n"
    s += "# resource match and its caller printed CMP_Type4 failed 17 about two thousand\n"
    s += "# times per second, which flushed msgbuf. An already-installed type counts as\n"
    s += "# success here and the type-4 resource publish is gone, so the kext is never\n"
    s += "# pulled back in. The tag reads rmxZ1q22.\n"
    s += line + "\n"
    series.write_text(s)
    print("series appended")
else:
    print("series already has it")

print("tail:", series.read_text().splitlines()[-2:])
