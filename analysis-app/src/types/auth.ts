export interface User {
  name: string
  email: string
}

export interface Session {
  token: string
  user: User
}
