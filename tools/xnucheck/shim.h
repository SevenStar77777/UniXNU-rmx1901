/* Host shim for bsd/kern/rmx1901_decmpfs_zlib.c.
 * Only the declarations that one file touches, with plausible signatures, so
 * `gcc -fsyntax-only` can type-check it without an xnu tree.  This is a lint
 * gate, not a build: nothing here runs. */
#ifndef LINT_SHIM_H
#define LINT_SHIM_H

#include <stddef.h>
#include <stdint.h>

#define __unused __attribute__((unused))

typedef unsigned char u_char;
typedef unsigned int u_int;
typedef uint64_t user_ssize_t;
typedef long long off_t;
typedef unsigned long vm_offset_t;
typedef unsigned long vm_size_t;
typedef unsigned long vm_map_t;
typedef int kern_return_t;
typedef int errno_t;
typedef int vfs_context_t;
typedef void *uio_t;

typedef struct vnode *vnode_t;
struct vnode {
	int v_type;
	int v_tag;
	int v_flag;
	int v_id;
	const char *v_name;
};

#define KERN_SUCCESS 0
#define KMA_DATA 0
#define VM_KERN_MEMORY_FILE 20
#define DECMPFS_REGISTRATION_VERSION 1
#define XATTR_RESOURCEFORK_NAME "com.apple.ResourceFork"
#define XATTR_NOSECURITY 0

#define EPERM 1
#define ENOENT 2
#define EIO 5
#define ENXIO 6
#define E2BIG 7
#define ENOMEM 12
#define EACCES 13
#define EINVAL 22

typedef struct decmpfs_header {
	uint32_t compression_type;
	uint32_t attr_size;
	uint64_t uncompressed_size;
} decmpfs_header;

typedef struct decmpfs_disk_header {
	uint32_t compression_type;
	uint32_t attr_size;
	uint64_t uncompressed_size;
} decmpfs_disk_header;

typedef struct decmpfs_vector {
	unsigned char *buf;
	user_ssize_t size;
} decmpfs_vector;

typedef struct decmpfs_registration {
	int decmpfs_registration;
	int (*validate)(vnode_t, vfs_context_t, decmpfs_header *);
	int (*adjust_fetch)(vnode_t, vfs_context_t, decmpfs_header *, off_t *,
	    user_ssize_t *);
	int (*fetch)(vnode_t, vfs_context_t, decmpfs_header *, off_t,
	    user_ssize_t, int, decmpfs_vector *, uint64_t *);
	void (*free_data)(void *);
	int (*get_flags)(vnode_t, vfs_context_t);
} decmpfs_registration;

extern vfs_context_t decmpfs_ctx;
extern vm_map_t kernel_map;

kern_return_t kmem_alloc(vm_map_t, vm_offset_t *, vm_size_t, int, int);
void kmem_free(vm_map_t, vm_offset_t, vm_size_t);
void *kalloc_data(size_t, int);
void kfree_data(void *, size_t);
int vn_getxattr(vnode_t, const char *, void *, size_t *, int, vfs_context_t);
int vn_rdwr_64(int, vnode_t, uint64_t, int, off_t, int, uio_t *,
    vfs_context_t, int *);
int vnode_lookup(const char *, int, vnode_t *, vfs_context_t);
int vnode_put(vnode_t);
int vnode_rele(vnode_t);
int vnode_getnamedstream(vnode_t, vnode_t *, const char *, int, int,
    vfs_context_t);

#define NS_OPEN 0
#define UIO_READ 0
#define UIO_SYSSPACE 0
uio_t uio_create(int, off_t, int, int);
void uio_free(uio_t);
user_ssize_t uio_resid(uio_t);
int uio_addiov(uio_t, uintptr_t, uint64_t);
int VNOP_READ(vnode_t, uio_t, int, vfs_context_t);

void *memset(void *, int, size_t);
void *memcpy(void *, const void *, size_t);

/* zlib, as the kernel links it */
typedef unsigned char Bytef;
typedef unsigned int uInt;
typedef unsigned long uLong;
typedef void *voidpf;

typedef struct z_stream {
	Bytef *next_in;
	uInt avail_in;
	uLong total_in;
	Bytef *next_out;
	uInt avail_out;
	uLong total_out;
	char *msg;
	void *state;
	void *(*zalloc)(voidpf, uInt, uInt);
	void (*zfree)(voidpf, voidpf);
	void *opaque;
	int data_type;
	uLong adler;
	uLong reserved;
} z_stream;

#define Z_NO_FLUSH 0
#define Z_FINISH 4
#define Z_OK 0
#define Z_STREAM_END 1
#define Z_NEED_DICT 2
#define Z_STREAM_ERROR (-2)
#define Z_DATA_ERROR (-3)
#define Z_MEM_ERROR (-4)
#define Z_BUF_ERROR (-5)

#define Z_WAITOK 0x0002
#define Z_ZERO 0x0004

extern int inflate(z_stream *, int);
extern int inflateInit2_(z_stream *, int, const char *);
extern int inflateEnd(z_stream *);
#define inflateInit2(s, wb) inflateInit2_((s), (wb), "1.2.11")

void boot_progress_stage(const char *);

#endif
