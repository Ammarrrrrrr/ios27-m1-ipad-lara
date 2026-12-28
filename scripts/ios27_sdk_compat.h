// Build shim for compiling Terminus against the Xcode 26.x (iOS 26.x) SDK.
//
// Terminus targets iOS 27.x, where `vm_statistics64` (HOST_VM_INFO64) grew
// from 0xa0 bytes to 0x1a0 bytes (104 integer_t words) by appending 32
// uint64_t fields (rust-lang/libc PR 5253; Apple's XNU headers). The app only
// passes the struct to host_statistics64() as an opaque buffer and never reads
// individual fields, so an opaque 0x1a0-byte type gives the exact iOS 27 ABI
// while building with the older SDK headers.
//
// Use with: OTHER_CFLAGS='-include /Users/ammar/ios27-lab/local/ios27_sdk_compat.h'
#ifndef IOS27_SDK_COMPAT_H
#define IOS27_SDK_COMPAT_H

#include <mach/mach.h>

#if __IPHONE_OS_VERSION_MAX_ALLOWED < 270000
typedef struct { uint64_t opaque[52]; } KRWVmStatistics64_27;

#undef HOST_VM_INFO64_COUNT
#define HOST_VM_INFO64_COUNT ((mach_msg_type_number_t)0x68) /* 104 words, 0x1a0 bytes */
#undef vm_statistics64_data_t
#define vm_statistics64_data_t KRWVmStatistics64_27
#endif

#endif
