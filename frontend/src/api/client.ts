export type EventPhase = 'open' | 'waiting' | 'revealed'
export type SubmissionStatus = 'pending' | 'approved' | 'rejected'

export interface PublicStatus {
  phase: EventPhase
  approved_count: number
  submission_deadline: string
  reveal_time: string
  event_location: string
  matching_generated: boolean
  awaiting_match: boolean
  server_time: string
}

export interface SubmissionSummary {
  email: string
  nickname: string
  short_description: string
  status: SubmissionStatus
  rejection_reason: string | null
  updated_at: string
}

export interface RevealMatch {
  give_to: {
    nickname: string
    email: string
  }
  receive_from: {
    nickname: string
    email: string
    short_description: string
  }
}

export interface QueryResult {
  phase: EventPhase
  reveal_time: string
  event_location: string
  submission: SubmissionSummary
  match: RevealMatch | null
}

export interface AdminSubmission {
  id: number
  email: string
  nickname: string
  short_description: string
  detailed_description: string
  status: SubmissionStatus
  rejection_reason: string | null
  reviewed_at: string | null
  created_at: string
  updated_at: string
}

export interface AdminAssignment {
  giver_id: number
  giver_nickname: string
  giver_email: string
  giver_short_description: string
  receiver_id: number
  receiver_nickname: string
  receiver_email: string
  reveal_notified_at: string | null
}

export interface AdminOverview {
  phase: EventPhase
  submission_deadline: string
  reveal_time: string
  event_location: string
  matching_generated_at: string | null
  awaiting_match: boolean
  approved_count: number
  pending_count: number
  rejected_count: number
  matched_count: number
  notified_count: number
  server_time: string
  submissions: AdminSubmission[]
  assignments: AdminAssignment[]
}

export interface AdminReviewActionResult {
  message: string
  submission: AdminSubmission
  mail_sent: boolean
  mail_error: string | null
  cleared_matching: boolean
}

export interface AdminNotifyResult {
  message: string
  sent_count: number
  failed_count: number
  already_notified_count: number
  errors: string[]
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'https://christmas.ememememem.space').replace(
  /\/+$/,
  '',
)

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }

  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    })
  } catch {
    throw new ApiError('无法连接到服务器，请检查网络或稍后再试。', 0)
  }

  let body: any = null
  try {
    body = await res.json()
  } catch {
    body = null
  }

  if (!res.ok) {
    let detail = '请求失败，请稍后重试。'
    if (body?.detail) {
      if (typeof body.detail === 'string') {
        detail = body.detail
      } else if (Array.isArray(body.detail) && body.detail[0]?.msg) {
        detail = body.detail[0].msg
      }
    }
    throw new ApiError(detail, res.status)
  }

  return body as T
}

export const api = {
  getPublicStatus(): Promise<PublicStatus> {
    return request('/api/public/status')
  },

  sendOtp(email: string, purpose: 'submit' | 'query'): Promise<{
    message: string
    cooldown_seconds: number
    expires_in_seconds: number
  }> {
    return request('/api/public/otp/send', {
      method: 'POST',
      body: JSON.stringify({ email, purpose }),
    })
  },

  submitGift(payload: {
    email: string
    otp_code: string
    nickname: string
    short_description: string
    detailed_description: string
  }): Promise<{ message: string; submission: SubmissionSummary }> {
    return request('/api/public/submissions', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  queryStatus(payload: { email: string; otp_code: string }): Promise<QueryResult> {
    return request('/api/public/query', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  adminLogin(password: string): Promise<{ token: string; expires_in_seconds: number }> {
    return request('/api/admin/login', {
      method: 'POST',
      body: JSON.stringify({ password }),
    })
  },

  adminOverview(token: string): Promise<AdminOverview> {
    return request('/api/admin/overview', {
      headers: { Authorization: `Bearer ${token}` },
    })
  },

  adminApprove(token: string, id: number): Promise<AdminReviewActionResult> {
    return request(`/api/admin/submissions/${id}/approve`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    })
  },

  adminReject(token: string, id: number, reason: string): Promise<AdminReviewActionResult> {
    return request(`/api/admin/submissions/${id}/reject`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ reason }),
    })
  },

  adminUpdateSettings(
    token: string,
    payload: {
      submission_deadline: string
      reveal_time: string
      event_location: string
    },
  ): Promise<{
    message: string
    submission_deadline: string
    reveal_time: string
    event_location: string
    phase: EventPhase
  }> {
    return request('/api/admin/settings', {
      method: 'PUT',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    })
  },

  adminTriggerMatch(
    token: string,
    payload: { allow_before_deadline: boolean; allow_with_pending: boolean },
  ): Promise<{
    message: string
    matched_count: number
    matching_generated_at: string
    phase: EventPhase
  }> {
    return request('/api/admin/match', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    })
  },

  adminNotifyReveal(token: string): Promise<AdminNotifyResult> {
    return request('/api/admin/notify-reveal', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    })
  },
}
