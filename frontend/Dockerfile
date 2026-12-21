
# 1단계: 빌드 (Node.js)
FROM node:20-alpine AS build

WORKDIR /app

# 패키지 파일 복사 및 종속성 설치
COPY package*.json ./
RUN npm ci

# 프론트엔드 전체 소스 복사
COPY . .

# Vite 환경변수 설정
ARG VITE_API_BASE_URL
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

# 프로덕션 빌드
RUN npm run build


# 2단계: 실행 (Nginx)
FROM nginx:stable-alpine

# Nginx 설정 파일 복사
COPY nginx.conf /etc/nginx/conf.d/default.conf

# 빌드 결과물 복사
COPY --from=build /app/dist /usr/share/nginx/html

# 포트 설정
EXPOSE 80

# Nginx 실행
CMD ["nginx", "-g", "daemon off;"]
