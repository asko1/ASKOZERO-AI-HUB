//! Windows process-tree ownership for long-running external Worker tasks.
//!
//! A Tokio Child::kill() only terminates the direct Python Worker. Native
//! engines such as sd-cli.exe are descendants and can otherwise keep running.
//! Assigning the Worker to a Job Object makes all ordinary descendants members
//! of the same job; KILL_ON_JOB_CLOSE also covers app shutdown and abnormal exits.

#[cfg(windows)]
use std::{ffi::c_void, mem::{size_of, zeroed}, ptr::null_mut};

#[cfg(windows)]
pub struct ProcessTreeGuard {
    handle: usize,
}

#[cfg(windows)]
impl ProcessTreeGuard {
    pub fn attach(pid: u32) -> Result<Self, String> {
        const PROCESS_TERMINATE: u32 = 0x0001;
        const PROCESS_SET_QUOTA: u32 = 0x0100;
        const JOB_OBJECT_EXTENDED_LIMIT_INFORMATION: u32 = 9;
        const JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: u32 = 0x0000_2000;

        #[repr(C)]
        struct JobObjectBasicLimitInformation {
            per_process_user_time_limit: i64,
            per_job_user_time_limit: i64,
            limit_flags: u32,
            minimum_working_set_size: usize,
            maximum_working_set_size: usize,
            active_process_limit: u32,
            affinity: usize,
            priority_class: u32,
            scheduling_class: u32,
        }
        #[repr(C)]
        struct IoCounters {
            read_operation_count: u64,
            write_operation_count: u64,
            other_operation_count: u64,
            read_transfer_count: u64,
            write_transfer_count: u64,
            other_transfer_count: u64,
        }
        #[repr(C)]
        struct JobObjectExtendedLimitInformation {
            basic_limit_information: JobObjectBasicLimitInformation,
            io_info: IoCounters,
            process_memory_limit: usize,
            job_memory_limit: usize,
            peak_process_memory_used: usize,
            peak_job_memory_used: usize,
        }

        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn CreateJobObjectW(attributes: *mut c_void, name: *const u16) -> *mut c_void;
            fn SetInformationJobObject(job: *mut c_void, info_class: u32, info: *const c_void, info_len: u32) -> i32;
            fn OpenProcess(access: u32, inherit: i32, process_id: u32) -> *mut c_void;
            fn AssignProcessToJobObject(job: *mut c_void, process: *mut c_void) -> i32;
            fn CloseHandle(handle: *mut c_void) -> i32;
            fn GetLastError() -> u32;
        }

        let job = unsafe { CreateJobObjectW(null_mut(), std::ptr::null()) };
        if job.is_null() {
            return Err(format!("CreateJobObjectW failed with Win32 error {}.", unsafe { GetLastError() }));
        }

        let mut limits: JobObjectExtendedLimitInformation = unsafe { zeroed() };
        limits.basic_limit_information.limit_flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        let configured = unsafe {
            SetInformationJobObject(
                job,
                JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                &limits as *const _ as *const c_void,
                size_of::<JobObjectExtendedLimitInformation>() as u32,
            )
        };
        if configured == 0 {
            let error = unsafe { GetLastError() };
            unsafe { CloseHandle(job); }
            return Err(format!("SetInformationJobObject(KILL_ON_JOB_CLOSE) failed with Win32 error {error}."));
        }

        let process = unsafe { OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, 0, pid) };
        if process.is_null() {
            let error = unsafe { GetLastError() };
            unsafe { CloseHandle(job); }
            return Err(format!("OpenProcess({pid}) failed with Win32 error {error}."));
        }
        let assigned = unsafe { AssignProcessToJobObject(job, process) };
        let assign_error = if assigned == 0 { Some(unsafe { GetLastError() }) } else { None };
        unsafe { CloseHandle(process); }
        if let Some(error) = assign_error {
            unsafe { CloseHandle(job); }
            return Err(format!("AssignProcessToJobObject({pid}) failed with Win32 error {error}; nested Job Objects may be restricted by the parent process."));
        }

        eprintln!("[ASKOZERO][PROCESS_TREE] Worker PID {pid} assigned to a kill-on-close Windows Job Object.");
        Ok(Self { handle: job as usize })
    }

    pub fn terminate(&self) -> Result<(), String> {
        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn TerminateJobObject(job: *mut std::ffi::c_void, exit_code: u32) -> i32;
            fn GetLastError() -> u32;
        }
        let result = unsafe { TerminateJobObject(self.handle as *mut std::ffi::c_void, 1) };
        if result == 0 {
            return Err(format!("TerminateJobObject failed with Win32 error {}.", unsafe { GetLastError() }));
        }
        Ok(())
    }

    /// Wait until Windows reports zero active processes in the Job Object.
    /// A successful TerminateJobObject request alone is asynchronous; this
    /// prevents the UI from treating a task as fully stopped while sd-cli.exe
    /// is still exiting.
    pub fn wait_until_empty(&self, timeout: std::time::Duration) -> Result<(), String> {
        #[repr(C)]
        struct JobObjectBasicAccountingInformation {
            total_user_time: i64,
            total_kernel_time: i64,
            this_period_total_user_time: i64,
            this_period_total_kernel_time: i64,
            total_page_fault_count: u32,
            total_processes: u32,
            active_processes: u32,
            total_terminated_processes: u32,
        }
        #[link(name = "kernel32")]
        unsafe extern "system" {
            fn QueryInformationJobObject(job: *mut std::ffi::c_void, info_class: u32, info: *mut std::ffi::c_void, info_len: u32, return_len: *mut u32) -> i32;
            fn GetLastError() -> u32;
        }
        let deadline = std::time::Instant::now() + timeout;
        loop {
            let mut info: JobObjectBasicAccountingInformation = unsafe { zeroed() };
            let mut returned = 0u32;
            let ok = unsafe {
                QueryInformationJobObject(
                    self.handle as *mut std::ffi::c_void,
                    1, // JobObjectBasicAccountingInformation
                    &mut info as *mut _ as *mut c_void,
                    size_of::<JobObjectBasicAccountingInformation>() as u32,
                    &mut returned,
                )
            };
            if ok == 0 {
                return Err(format!("QueryInformationJobObject failed with Win32 error {}.", unsafe { GetLastError() }));
            }
            if info.active_processes == 0 { return Ok(()); }
            if std::time::Instant::now() >= deadline {
                return Err(format!("Timed out waiting for {} Job Object process(es) to exit.", info.active_processes));
            }
            std::thread::sleep(std::time::Duration::from_millis(40));
        }
    }
}

#[cfg(windows)]
impl Drop for ProcessTreeGuard {
    fn drop(&mut self) {
        #[link(name = "kernel32")]
        unsafe extern "system" { fn CloseHandle(handle: *mut std::ffi::c_void) -> i32; }
        if self.handle != 0 {
            // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE terminates every remaining
            // process in this task, including sd-cli.exe and its descendants.
            unsafe { CloseHandle(self.handle as *mut std::ffi::c_void); }
            self.handle = 0;
        }
    }
}
